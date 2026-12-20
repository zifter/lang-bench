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

// decodeTables holds, for each character position within a quad, the
// character's 6-bit value already shifted into place within a 24-bit group.
// Bytes outside the alphabet map to 0xFFFFFFFF so that OR-ing the four
// lookups of a quad sets bits above bit 23 if any character is invalid.
var decodeTables = func() (t [4][256]uint32) {
	for i := range t {
		for c := range t[i] {
			t[i][c] = 0xFFFFFFFF
		}
	}
	for v, c := range []byte(alphabet) {
		t[0][c] = uint32(v) << 18
		t[1][c] = uint32(v) << 12
		t[2][c] = uint32(v) << 6
		t[3][c] = uint32(v)
	}
	return t
}()

// decodeQuad returns the 24-bit group for a 4-character quad; any bit above
// bit 23 being set signals an invalid character.
func decodeQuad(q []byte) uint32 {
	_ = q[3]
	return decodeTables[0][q[0]] | decodeTables[1][q[1]] |
		decodeTables[2][q[2]] | decodeTables[3][q[3]]
}

// putUint64BE stores v big-endian in b[0:8]. It mirrors
// binary.BigEndian.PutUint64, which the compiler lowers to a single store.
func putUint64BE(b []byte, v uint64) {
	_ = b[7]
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
	// Two spare bytes let the fast loop store 8 bytes at a time.
	out := make([]byte, n+2)

	si, di := 0, 0
	// Fast path: two quads -> 6 output bytes, written as one 8-byte store.
	for ; len(text)-si >= 8; si, di = si+8, di+6 {
		a := decodeQuad(text[si : si+4])
		b := decodeQuad(text[si+4 : si+8])
		if (a|b)>>24 != 0 {
			return nil, errInvalid
		}
		putUint64BE(out[di:], uint64(a)<<40|uint64(b)<<16)
	}
	if si < len(text) {
		a := decodeQuad(text[si : si+4])
		if a>>24 != 0 {
			return nil, errInvalid
		}
		out[di] = byte(a >> 16)
		out[di+1] = byte(a >> 8)
		out[di+2] = byte(a)
	}
	return out[:n], nil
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
