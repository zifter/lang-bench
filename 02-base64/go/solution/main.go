// Base64 decoding (RFC 4648, standard alphabet, no padding, no whitespace).
package main

import (
	"errors"
	"fmt"
	"os"
	"time"
)

// BEGIN ALGORITHM
const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"

var table = func() (t [256]byte) {
	for i := range t {
		t[i] = 0xFF
	}
	for i := 0; i < len(alphabet); i++ {
		t[alphabet[i]] = byte(i)
	}
	return
}()

var errInvalid = errors.New("invalid input")

func decode(text []byte) ([]byte, error) {
	if len(text)%4 != 0 {
		return nil, errInvalid
	}
	out := make([]byte, len(text)/4*3)
	for i, o := 0, 0; i < len(text); i, o = i+4, o+3 {
		a, b, c, d := table[text[i]], table[text[i+1]], table[text[i+2]], table[text[i+3]]
		if (a|b|c|d)&0xC0 != 0 { // valid sextets are below 64
			return nil, errInvalid
		}
		word := uint32(a)<<18 | uint32(b)<<12 | uint32(c)<<6 | uint32(d)
		out[o] = byte(word >> 16)
		out[o+1] = byte(word >> 8)
		out[o+2] = byte(word)
	}
	return out, nil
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
