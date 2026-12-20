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

const invalidSextet = 0xFF

// decodeTable maps an input byte to its 6-bit value, or invalidSextet if the
// byte is not in the standard alphabet. Every valid value fits in 6 bits, so
// OR-ing all looked-up values together exposes any invalid byte via bit 7.
var decodeTable = func() (t [256]byte) {
	const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
	for i := range t {
		t[i] = invalidSextet
	}
	for i := 0; i < len(alphabet); i++ {
		t[alphabet[i]] = byte(i)
	}
	return t
}()

// decode decodes Base64 (standard alphabet, no padding, no whitespace).
// It returns errInvalid if the text is not valid in this format.
func decode(text []byte) ([]byte, error) {
	n := len(text)
	if n%4 != 0 {
		return nil, errInvalid
	}
	outLen := n / 4 * 3
	dst := make([]byte, outLen)
	tbl := &decodeTable

	var bad byte // OR of all looked-up values; bit 7 set means invalid input
	si, di := 0, 0

	// Main loop: 8 input chars -> 6 output bytes, validity checked once at the end.
	for ; si+8 <= n; si, di = si+8, di+6 {
		s := text[si : si+8 : si+8]
		a0, a1, a2, a3 := tbl[s[0]], tbl[s[1]], tbl[s[2]], tbl[s[3]]
		a4, a5, a6, a7 := tbl[s[4]], tbl[s[5]], tbl[s[6]], tbl[s[7]]
		bad |= a0 | a1 | a2 | a3 | a4 | a5 | a6 | a7
		v := uint64(a0)<<42 | uint64(a1)<<36 | uint64(a2)<<30 | uint64(a3)<<24 |
			uint64(a4)<<18 | uint64(a5)<<12 | uint64(a6)<<6 | uint64(a7)
		d := dst[di : di+6 : di+6]
		d[0], d[1], d[2] = byte(v>>40), byte(v>>32), byte(v>>24)
		d[3], d[4], d[5] = byte(v>>16), byte(v>>8), byte(v)
	}

	// Tail: at most one remaining quad.
	if si < n {
		s := text[si : si+4 : si+4]
		a0, a1, a2, a3 := tbl[s[0]], tbl[s[1]], tbl[s[2]], tbl[s[3]]
		bad |= a0 | a1 | a2 | a3
		v := uint32(a0)<<18 | uint32(a1)<<12 | uint32(a2)<<6 | uint32(a3)
		d := dst[di : di+3 : di+3]
		d[0], d[1], d[2] = byte(v>>16), byte(v>>8), byte(v)
	}

	if bad&0x80 != 0 {
		return nil, errInvalid
	}
	return dst, nil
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
