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
//
// The block counter is 32 bits wide and wraps around modulo 2^32, as in the RFC's reference description.
func xorStream(key *[32]byte, counter uint32, nonce *[12]byte, data []byte) {
	var s [16]uint32
	s[0], s[1], s[2], s[3] = 0x61707865, 0x3320646e, 0x79622d32, 0x6b206574
	for i := 0; i < 8; i++ {
		s[4+i] = binary.LittleEndian.Uint32(key[4*i:])
	}
	s[12] = counter
	s[13] = binary.LittleEndian.Uint32(nonce[0:])
	s[14] = binary.LittleEndian.Uint32(nonce[4:])
	s[15] = binary.LittleEndian.Uint32(nonce[8:])

	var ks [blockSize]byte
	for len(data) >= blockSize {
		xorBlock(&s, (*[blockSize]byte)(data))
		s[12]++
		data = data[blockSize:]
	}
	if len(data) > 0 {
		xorBlock(&s, &ks) // ks is zero, so this yields the raw keystream
		for i := range data {
			data[i] ^= ks[i]
		}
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

// xorBlock computes the ChaCha20 block for state s (RFC 8439, section 2.3) and XORs it into dst.
func xorBlock(s *[16]uint32, dst *[blockSize]byte) {
	x0, x1, x2, x3 := s[0], s[1], s[2], s[3]
	x4, x5, x6, x7 := s[4], s[5], s[6], s[7]
	x8, x9, x10, x11 := s[8], s[9], s[10], s[11]
	x12, x13, x14, x15 := s[12], s[13], s[14], s[15]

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

	le := binary.LittleEndian
	le.PutUint32(dst[0:], le.Uint32(dst[0:])^(x0+s[0]))
	le.PutUint32(dst[4:], le.Uint32(dst[4:])^(x1+s[1]))
	le.PutUint32(dst[8:], le.Uint32(dst[8:])^(x2+s[2]))
	le.PutUint32(dst[12:], le.Uint32(dst[12:])^(x3+s[3]))
	le.PutUint32(dst[16:], le.Uint32(dst[16:])^(x4+s[4]))
	le.PutUint32(dst[20:], le.Uint32(dst[20:])^(x5+s[5]))
	le.PutUint32(dst[24:], le.Uint32(dst[24:])^(x6+s[6]))
	le.PutUint32(dst[28:], le.Uint32(dst[28:])^(x7+s[7]))
	le.PutUint32(dst[32:], le.Uint32(dst[32:])^(x8+s[8]))
	le.PutUint32(dst[36:], le.Uint32(dst[36:])^(x9+s[9]))
	le.PutUint32(dst[40:], le.Uint32(dst[40:])^(x10+s[10]))
	le.PutUint32(dst[44:], le.Uint32(dst[44:])^(x11+s[11]))
	le.PutUint32(dst[48:], le.Uint32(dst[48:])^(x12+s[12]))
	le.PutUint32(dst[52:], le.Uint32(dst[52:])^(x13+s[13]))
	le.PutUint32(dst[56:], le.Uint32(dst[56:])^(x14+s[14]))
	le.PutUint32(dst[60:], le.Uint32(dst[60:])^(x15+s[15]))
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
