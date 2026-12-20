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
	const (
		c0 = 0x61707865 // "expa"
		c1 = 0x3320646e // "nd 3"
		c2 = 0x79622d32 // "2-by"
		c3 = 0x6b206574 // "te k"
	)
	k0 := binary.LittleEndian.Uint32(key[0:])
	k1 := binary.LittleEndian.Uint32(key[4:])
	k2 := binary.LittleEndian.Uint32(key[8:])
	k3 := binary.LittleEndian.Uint32(key[12:])
	k4 := binary.LittleEndian.Uint32(key[16:])
	k5 := binary.LittleEndian.Uint32(key[20:])
	k6 := binary.LittleEndian.Uint32(key[24:])
	k7 := binary.LittleEndian.Uint32(key[28:])
	n0 := binary.LittleEndian.Uint32(nonce[0:])
	n1 := binary.LittleEndian.Uint32(nonce[4:])
	n2 := binary.LittleEndian.Uint32(nonce[8:])

	var tail [blockSize]byte
	for len(data) > 0 {
		x0, x1, x2, x3 := uint32(c0), uint32(c1), uint32(c2), uint32(c3)
		x4, x5, x6, x7 := k0, k1, k2, k3
		x8, x9, x10, x11 := k4, k5, k6, k7
		x12, x13, x14, x15 := counter, n0, n1, n2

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

		// Process a full block directly in data; a partial final block goes through a scratch buffer.
		block := data
		partial := len(data) < blockSize
		if partial {
			copy(tail[:], data)
			block = tail[:]
		}
		block = block[:blockSize]

		xorWord(block[0:], x0+c0)
		xorWord(block[4:], x1+c1)
		xorWord(block[8:], x2+c2)
		xorWord(block[12:], x3+c3)
		xorWord(block[16:], x4+k0)
		xorWord(block[20:], x5+k1)
		xorWord(block[24:], x6+k2)
		xorWord(block[28:], x7+k3)
		xorWord(block[32:], x8+k4)
		xorWord(block[36:], x9+k5)
		xorWord(block[40:], x10+k6)
		xorWord(block[44:], x11+k7)
		xorWord(block[48:], x12+counter)
		xorWord(block[52:], x13+n0)
		xorWord(block[56:], x14+n1)
		xorWord(block[60:], x15+n2)

		if partial {
			copy(data, tail[:])
			return
		}
		data = data[blockSize:]
		counter++ // wraps modulo 2^32, as the 32-bit block counter does
	}
}

const blockSize = 64

// quarterRound is the ChaCha quarter round (RFC 8439, section 2.1).
func quarterRound(a, b, c, d uint32) (uint32, uint32, uint32, uint32) {
	a += b
	d ^= a
	d = d<<16 | d>>16
	c += d
	b ^= c
	b = b<<12 | b>>20
	a += b
	d ^= a
	d = d<<8 | d>>24
	c += d
	b ^= c
	b = b<<7 | b>>25
	return a, b, c, d
}

// xorWord XORs the little-endian encoding of v into the first four bytes of b.
func xorWord(b []byte, v uint32) {
	binary.LittleEndian.PutUint32(b, binary.LittleEndian.Uint32(b)^v)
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
