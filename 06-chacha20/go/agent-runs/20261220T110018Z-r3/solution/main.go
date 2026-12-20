// ChaCha20 (RFC 8439): encrypt a message. A benchmark, not production crypto: use a vetted library for that.
package main

import (
	"encoding/binary"
	"fmt"
	"os"
	"time"
)

// BEGIN ALGORITHM
// xorStream encrypts (or decrypts) data in place with ChaCha20 (RFC 8439, section 2.4): the keystream
// blocks for counter, counter + 1, ... XORed into the data.
func xorStream(key *[32]byte, counter uint32, nonce *[12]byte, data []byte) {
	le := binary.LittleEndian
	var state [16]uint32
	state[0], state[1], state[2], state[3] = 0x61707865, 0x3320646e, 0x79622d32, 0x6b206574
	for i := 0; i < 8; i++ {
		state[4+i] = le.Uint32(key[4*i:])
	}
	state[12] = counter
	state[13] = le.Uint32(nonce[0:])
	state[14] = le.Uint32(nonce[4:])
	state[15] = le.Uint32(nonce[8:])

	var ks [16]uint32
	for len(data) >= 64 {
		chachaBlock(&state, &ks)
		block := data[:64:64]
		for i, k := range ks {
			le.PutUint32(block[4*i:], le.Uint32(block[4*i:])^k)
		}
		data = data[64:]
		state[12]++ // the 32-bit block counter wraps around
	}
	if len(data) > 0 {
		chachaBlock(&state, &ks)
		var buf [64]byte
		for i, k := range ks {
			le.PutUint32(buf[4*i:], k)
		}
		for i := range data {
			data[i] ^= buf[i]
		}
	}
}

// rotl rotates x left by n bits; the compiler turns it into a single rotate instruction.
func rotl(x uint32, n uint) uint32 {
	return x<<n | x>>(32-n)
}

// quarterRound is the ChaCha quarter round (RFC 8439, section 2.1).
func quarterRound(a, b, c, d uint32) (uint32, uint32, uint32, uint32) {
	a += b
	d = rotl(d^a, 16)
	c += d
	b = rotl(b^c, 12)
	a += b
	d = rotl(d^a, 8)
	c += d
	b = rotl(b^c, 7)
	return a, b, c, d
}

// chachaBlock computes the keystream block for state into out (RFC 8439, section 2.3), as words.
func chachaBlock(state, out *[16]uint32) {
	x0, x1, x2, x3 := state[0], state[1], state[2], state[3]
	x4, x5, x6, x7 := state[4], state[5], state[6], state[7]
	x8, x9, x10, x11 := state[8], state[9], state[10], state[11]
	x12, x13, x14, x15 := state[12], state[13], state[14], state[15]

	for i := 0; i < 10; i++ {
		// Column rounds.
		x0, x4, x8, x12 = quarterRound(x0, x4, x8, x12)
		x1, x5, x9, x13 = quarterRound(x1, x5, x9, x13)
		x2, x6, x10, x14 = quarterRound(x2, x6, x10, x14)
		x3, x7, x11, x15 = quarterRound(x3, x7, x11, x15)
		// Diagonal rounds.
		x0, x5, x10, x15 = quarterRound(x0, x5, x10, x15)
		x1, x6, x11, x12 = quarterRound(x1, x6, x11, x12)
		x2, x7, x8, x13 = quarterRound(x2, x7, x8, x13)
		x3, x4, x9, x14 = quarterRound(x3, x4, x9, x14)
	}

	out[0], out[1], out[2], out[3] = x0+state[0], x1+state[1], x2+state[2], x3+state[3]
	out[4], out[5], out[6], out[7] = x4+state[4], x5+state[5], x6+state[6], x7+state[7]
	out[8], out[9], out[10], out[11] = x8+state[8], x9+state[9], x10+state[10], x11+state[11]
	out[12], out[13], out[14], out[15] = x12+state[12], x13+state[13], x14+state[14], x15+state[15]
}

// END ALGORITHM

func main() {
	input, err := os.ReadFile(os.Args[1])
	if err != nil {
		panic(err)
	}
	key := (*[32]byte)(input[:32])
	nonce := (*[12]byte)(input[32:44])
	counter := binary.LittleEndian.Uint32(input[44:48])
	data := input[48:]

	start := time.Now()
	xorStream(key, counter, nonce, data)
	elapsed := time.Since(start)

	os.Stdout.Write(data)
	fmt.Fprintf(os.Stderr, "time_ns=%d\n", elapsed.Nanoseconds())
}
