// ChaCha20 (RFC 8439): encrypt a message. A benchmark, not production crypto: use a vetted library for that.
package main

import (
	"encoding/binary"
	"fmt"
	"math/bits"
	"os"
	"time"
)

// BEGIN ALGORITHM
func quarterRound(s *[16]uint32, a, b, c, d int) {
	s[a] += s[b]
	s[d] = bits.RotateLeft32(s[d]^s[a], 16)
	s[c] += s[d]
	s[b] = bits.RotateLeft32(s[b]^s[c], 12)
	s[a] += s[b]
	s[d] = bits.RotateLeft32(s[d]^s[a], 8)
	s[c] += s[d]
	s[b] = bits.RotateLeft32(s[b]^s[c], 7)
}

// block returns the 64-byte keystream block for one counter value (RFC 8439, section 2.3).
func block(key *[32]byte, counter uint32, nonce *[12]byte) (out [64]byte) {
	init := [16]uint32{0x61707865, 0x3320646e, 0x79622d32, 0x6b206574}
	for i := 0; i < 8; i++ {
		init[4+i] = binary.LittleEndian.Uint32(key[4*i:])
	}
	init[12] = counter
	for i := 0; i < 3; i++ {
		init[13+i] = binary.LittleEndian.Uint32(nonce[4*i:])
	}
	s := init
	for round := 0; round < 10; round++ {
		quarterRound(&s, 0, 4, 8, 12)
		quarterRound(&s, 1, 5, 9, 13)
		quarterRound(&s, 2, 6, 10, 14)
		quarterRound(&s, 3, 7, 11, 15)
		quarterRound(&s, 0, 5, 10, 15)
		quarterRound(&s, 1, 6, 11, 12)
		quarterRound(&s, 2, 7, 8, 13)
		quarterRound(&s, 3, 4, 9, 14)
	}
	for i := range s {
		binary.LittleEndian.PutUint32(out[4*i:], s[i]+init[i])
	}
	return
}

// xorStream encrypts (or decrypts) data in place (RFC 8439, section 2.4).
func xorStream(key *[32]byte, counter uint32, nonce *[12]byte, data []byte) {
	for offset := 0; offset < len(data); offset += 64 {
		ks := block(key, counter, nonce)
		chunk := data[offset:min(offset+64, len(data))]
		for i := range chunk {
			chunk[i] ^= ks[i]
		}
		counter++
	}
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
