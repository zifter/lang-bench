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
	// TODO: implement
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
