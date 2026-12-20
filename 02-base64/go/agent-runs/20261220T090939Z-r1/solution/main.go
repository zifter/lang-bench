// Base64 decoding (RFC 4648, standard alphabet, no padding, no whitespace).
package main

import (
	"errors"
	"fmt"
	"os"
	"time"
)

// BEGIN ALGORITHM
var errInvalid = errors.New("invalid input")

const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"

// invalid marks bytes outside the alphabet. Valid sextets are < 64, so any
// lookup result with bit 7 set flags an invalid byte when OR-ed together.
const invalid = 0xFF

// decodeMap maps an input byte to its 6-bit value, or invalid.
var decodeMap = func() (m [256]byte) {
	for i := range m {
		m[i] = invalid
	}
	for i := 0; i < len(alphabet); i++ {
		m[alphabet[i]] = byte(i)
	}
	return m
}()

// putUint64BE stores v big-endian in b[:8]; the compiler merges this
// into a single byte-swapped 64-bit store.
func putUint64BE(b []byte, v uint64) {
	_ = b[7] // bounds check hint
	b[0] = byte(v >> 56)
	b[1] = byte(v >> 48)
	b[2] = byte(v >> 40)
	b[3] = byte(v >> 32)
	b[4] = byte(v >> 24)
	b[5] = byte(v >> 16)
	b[6] = byte(v >> 8)
	b[7] = byte(v)
}

// decode decodes Base64 (standard alphabet, no padding, no whitespace).
// It returns errInvalid if the text is not valid in this format.
func decode(text []byte) ([]byte, error) {
	if len(text)%4 != 0 {
		return nil, errInvalid
	}
	n := len(text) / 4 * 3
	// Two bytes of slack let the fast loop store 8 bytes while advancing 6.
	buf := make([]byte, n+2)
	dst := buf
	src := text
	var bad byte // OR of all lookups; bit 7 set iff some byte was invalid

	// Fast path: 8 input bytes -> 6 output bytes, written as one 64-bit store.
	for len(src) >= 8 && len(dst) >= 8 {
		s := src[:8]
		c0, c1, c2, c3 := decodeMap[s[0]], decodeMap[s[1]], decodeMap[s[2]], decodeMap[s[3]]
		c4, c5, c6, c7 := decodeMap[s[4]], decodeMap[s[5]], decodeMap[s[6]], decodeMap[s[7]]
		bad |= c0 | c1 | c2 | c3 | c4 | c5 | c6 | c7
		v := uint64(c0)<<58 | uint64(c1)<<52 | uint64(c2)<<46 | uint64(c3)<<40 |
			uint64(c4)<<34 | uint64(c5)<<28 | uint64(c6)<<22 | uint64(c7)<<16
		putUint64BE(dst, v)
		src = src[8:]
		dst = dst[6:]
	}

	// Remaining whole quads.
	for len(src) >= 4 && len(dst) >= 3 {
		c0, c1, c2, c3 := decodeMap[src[0]], decodeMap[src[1]], decodeMap[src[2]], decodeMap[src[3]]
		bad |= c0 | c1 | c2 | c3
		v := uint32(c0)<<18 | uint32(c1)<<12 | uint32(c2)<<6 | uint32(c3)
		dst[0], dst[1], dst[2] = byte(v>>16), byte(v>>8), byte(v)
		src = src[4:]
		dst = dst[3:]
	}

	if bad&0x80 != 0 {
		return nil, errInvalid
	}
	return buf[:n], nil
}

// END ALGORITHM

func main() {
	text, err := os.ReadFile(os.Args[1])
	if err != nil {
		panic(err)
	}

	start := time.Now()
	out, err := decode(text)
	elapsed := time.Since(start)

	if err != nil {
		fmt.Println(err)
	} else {
		os.Stdout.Write(out)
	}
	fmt.Fprintf(os.Stderr, "time_ns=%d\n", elapsed.Nanoseconds())
}
