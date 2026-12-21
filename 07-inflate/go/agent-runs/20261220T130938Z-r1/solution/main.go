// Inflate: decompress a raw DEFLATE stream (RFC 1951).
package main

import (
	"errors"
	"fmt"
	"os"
	"time"
)

// BEGIN ALGORITHM
var errMalformed = errors.New("invalid input")

const (
	maxCodeLen = 15  // longest Huffman code DEFLATE allows
	maxMatch   = 258 // longest back-reference

	litlenBits = 10 // index bits of the primary literal/length table
	distBits   = 8  // index bits of the primary distance table
	clenBits   = 7  // code-length codes are at most 7 bits: no subtables

	// Worst case: every symbol needs its own subtable of 2^(15-bits) entries.
	litlenTableSize = 1<<litlenBits + 288<<(maxCodeLen-litlenBits)
	distTableSize   = 1<<distBits + 32<<(maxCodeLen-distBits)
)

// A table entry packs everything needed to decode one symbol:
//
//	bits  0-7   number of code bits to consume
//	bits  8-11  extra bits that follow the code (or index bits of a subtable)
//	bits 12-14  entry kind
//	bits 16-31  value: literal byte, length/distance base, or subtable offset
//
// The zero entry is kindInvalid, so unused slots reject the input.
const (
	kindInvalid = iota
	kindLiteral
	kindBase // length or distance base; extra bits follow
	kindEOB
	kindSub // pointer to a secondary table
)

func entryKind(e uint32) uint32 { return e >> 12 & 7 }

func makeInfo(kind, value, extra uint32) uint32 { return value<<16 | kind<<12 | extra<<8 }

var (
	litlenInfo [288]uint32
	distInfo   [32]uint32
	clenInfo   [19]uint32

	fixedLitlen [1 << litlenBits]uint32
	fixedDist   [1 << distBits]uint32
)

// clenOrder is the order in which code-length code lengths are transmitted.
var clenOrder = [19]uint8{16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15}

func init() {
	lengthBase := [29]uint32{3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31,
		35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258}
	lengthExtra := [29]uint32{0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2,
		3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0}
	distBase := [30]uint32{1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193,
		257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577}
	distExtra := [30]uint32{0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6,
		7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13}

	for i := 0; i < 256; i++ {
		litlenInfo[i] = makeInfo(kindLiteral, uint32(i), 0)
	}
	litlenInfo[256] = makeInfo(kindEOB, 0, 0)
	for i := range lengthBase {
		litlenInfo[257+i] = makeInfo(kindBase, lengthBase[i], lengthExtra[i])
	}
	// Symbols 286 and 287 (and distances 30 and 31) stay kindInvalid.
	for i := range distBase {
		distInfo[i] = makeInfo(kindBase, distBase[i], distExtra[i])
	}
	for i := range clenInfo {
		clenInfo[i] = makeInfo(kindLiteral, uint32(i), 0)
	}

	var lengths [288]uint8
	for i := range lengths {
		switch {
		case i < 144:
			lengths[i] = 8
		case i < 256:
			lengths[i] = 9
		case i < 280:
			lengths[i] = 7
		default:
			lengths[i] = 8
		}
	}
	if !buildTable(fixedLitlen[:], lengths[:], litlenBits, litlenInfo[:]) {
		panic("inflate: bad fixed literal/length code")
	}
	for i := 0; i < 32; i++ {
		lengths[i] = 5
	}
	if !buildTable(fixedDist[:], lengths[:32], distBits, distInfo[:]) {
		panic("inflate: bad fixed distance code")
	}
}

// reverseBits returns the low n bits of code in reverse order.
func reverseBits(code uint32, n uint) uint32 {
	var r uint32
	for i := uint(0); i < n; i++ {
		r = r<<1 | code&1
		code >>= 1
	}
	return r
}

// buildTable fills table with a decoding table for the canonical Huffman code
// described by lengths. Codes up to tableBits long resolve in the primary
// table; longer ones go through a subtable. It reports false if the code is
// over-subscribed. Unused slots of an incomplete code decode as invalid.
func buildTable(table []uint32, lengths []uint8, tableBits uint, info []uint32) bool {
	var count [maxCodeLen + 1]int
	for _, l := range lengths {
		count[l]++
	}
	count[0] = 0

	left := 1
	maxLen := uint(0)
	for l := 1; l <= maxCodeLen; l++ {
		left = left<<1 - count[l]
		if left < 0 {
			return false
		}
		if count[l] > 0 {
			maxLen = uint(l)
		}
	}

	// Sort symbols by code length, then by symbol value (canonical order).
	var offs [maxCodeLen + 1]int
	for l := 1; l < maxCodeLen; l++ {
		offs[l+1] = offs[l] + count[l]
	}
	total := offs[maxCodeLen] + count[maxCodeLen]
	var sorted [288]uint16
	for sym, l := range lengths {
		if l != 0 {
			sorted[offs[l]] = uint16(sym)
			offs[l]++
		}
	}

	primarySize := uint32(1) << tableBits
	primary := table[:primarySize]
	for i := range primary {
		primary[i] = 0
	}
	subBits := uint(0)
	if maxLen > tableBits {
		subBits = maxLen - tableBits
	}
	subSize := uint32(1) << subBits
	next := primarySize

	code := uint32(0)
	prevLen := uint(0)
	for _, sym := range sorted[:total] {
		l := uint(lengths[sym])
		code <<= l - prevLen
		prevLen = l
		rev := reverseBits(code, l)
		code++

		if l <= tableBits {
			e := info[sym] | uint32(l)
			for j := rev; j < primarySize; j += 1 << l {
				primary[j] = e
			}
			continue
		}

		p := rev & (primarySize - 1)
		if entryKind(primary[p]) != kindSub {
			primary[p] = makeInfo(kindSub, next, uint32(subBits)) | uint32(tableBits)
			sub := table[next : next+subSize]
			for i := range sub {
				sub[i] = 0
			}
			next += subSize
		}
		sub := table[primary[p]>>16:][:subSize]
		e := info[sym] | uint32(l-tableBits)
		for j := rev >> tableBits; j < subSize; j += 1 << (l - tableBits) {
			sub[j] = e
		}
	}
	return true
}

// decoder holds the bit-reader state and the per-block dynamic tables.
//
// pos counts every byte loaded into bitbuf, including the zero bytes fed in
// once the input runs out, so pos*8-bitcnt is always the number of bits
// consumed. A stream is truncated exactly when that exceeds len(in)*8.
type decoder struct {
	in     []byte
	pos    int
	bitbuf uint64
	bitcnt uint
	out    []byte

	litlen [litlenTableSize]uint32
	dist   [distTableSize]uint32
	clen   [1 << clenBits]uint32
}

// load64 reads 8 bytes little-endian; the compiler turns it into one load.
func load64(b []byte) uint64 {
	b = b[:8]
	return uint64(b[0]) | uint64(b[1])<<8 | uint64(b[2])<<16 | uint64(b[3])<<24 |
		uint64(b[4])<<32 | uint64(b[5])<<40 | uint64(b[6])<<48 | uint64(b[7])<<56
}

// refill tops the bit buffer up to at least 57 bits. It reports false once
// the reader has run so far past the end that the stream must be truncated.
func (d *decoder) refill() bool {
	if d.pos+8 <= len(d.in) {
		d.bitbuf |= load64(d.in[d.pos:]) << d.bitcnt
		d.pos += int((63 - d.bitcnt) >> 3)
		d.bitcnt |= 56
		return true
	}
	return d.refillSlow()
}

func (d *decoder) refillSlow() bool {
	for d.bitcnt <= 56 {
		if d.pos < len(d.in) {
			d.bitbuf |= uint64(d.in[d.pos]) << d.bitcnt
		} else if d.pos >= len(d.in)+8 {
			// More than 64 zero bits fed in: some were certainly consumed.
			return false
		}
		d.pos++
		d.bitcnt += 8
	}
	return true
}

// bits consumes and returns n bits; the caller must have refilled.
func (d *decoder) bits(n uint) uint32 {
	v := uint32(d.bitbuf & (1<<n - 1))
	d.bitbuf >>= n
	d.bitcnt -= n
	return v
}

// overrun reports whether more bits were consumed than the input holds.
func (d *decoder) overrun() bool {
	return d.pos*8-int(d.bitcnt) > len(d.in)*8
}

// inflate returns the decompressed bytes, or errMalformed if the stream is malformed.
func inflate(stream []byte) ([]byte, error) {
	d := &decoder{in: stream, out: make([]byte, 0, 4*len(stream)+maxMatch)}
	for {
		if !d.refill() {
			return nil, errMalformed
		}
		final := d.bits(1)
		var err error
		switch d.bits(2) {
		case 0:
			err = d.storedBlock()
		case 1:
			err = d.huffmanBlock(fixedLitlen[:], fixedDist[:])
		case 2:
			if err = d.readDynamicTables(); err == nil {
				err = d.huffmanBlock(d.litlen[:], d.dist[:])
			}
		default:
			err = errMalformed
		}
		if err == nil && d.overrun() {
			err = errMalformed
		}
		if err != nil {
			return nil, err
		}
		if final == 1 {
			return d.out, nil
		}
	}
}

func (d *decoder) storedBlock() error {
	d.bits(d.bitcnt & 7) // skip to a byte boundary
	if !d.refill() {
		return errMalformed
	}
	length := d.bits(16)
	nlength := d.bits(16)
	if length != ^nlength&0xffff {
		return errMalformed
	}
	// Hand the whole bytes still buffered back to the input.
	d.pos -= int(d.bitcnt >> 3)
	d.bitbuf, d.bitcnt = 0, 0
	if d.pos > len(d.in) || len(d.in)-d.pos < int(length) {
		return errMalformed
	}
	d.out = append(d.out, d.in[d.pos:d.pos+int(length)]...)
	d.pos += int(length)
	return nil
}

func (d *decoder) readDynamicTables() error {
	if !d.refill() {
		return errMalformed
	}
	nlit := int(d.bits(5)) + 257
	ndist := int(d.bits(5)) + 1
	nclen := int(d.bits(4)) + 4

	if !d.refill() {
		return errMalformed
	}
	var clenLengths [19]uint8
	for _, sym := range clenOrder[:nclen] {
		clenLengths[sym] = uint8(d.bits(3))
	}
	if !buildTable(d.clen[:], clenLengths[:], clenBits, clenInfo[:]) {
		return errMalformed
	}

	var lengths [288 + 32]uint8
	n := nlit + ndist
	for i := 0; i < n; {
		if !d.refill() {
			return errMalformed
		}
		e := d.clen[d.bitbuf&(1<<clenBits-1)]
		if entryKind(e) == kindInvalid {
			return errMalformed
		}
		d.bits(uint(e & 0xff))
		sym := e >> 16
		if sym < 16 {
			lengths[i] = uint8(sym)
			i++
			continue
		}
		var rep int
		var val uint8
		switch sym {
		case 16:
			if i == 0 {
				return errMalformed
			}
			val = lengths[i-1]
			rep = 3 + int(d.bits(2))
		case 17:
			rep = 3 + int(d.bits(3))
		default:
			rep = 11 + int(d.bits(7))
		}
		if i+rep > n {
			return errMalformed
		}
		for ; rep > 0; rep-- {
			lengths[i] = val
			i++
		}
	}

	if !buildTable(d.litlen[:], lengths[:nlit], litlenBits, litlenInfo[:]) ||
		!buildTable(d.dist[:], lengths[nlit:n], distBits, distInfo[:]) {
		return errMalformed
	}
	return nil
}

// huffmanBlock decodes one compressed block with the given tables. The hot
// loop keeps the bit reader in locals; one refill (>= 57 bits) covers a full
// length/distance pair (at most 15+5+15+13 = 48 bits).
func (d *decoder) huffmanBlock(litlen, dist []uint32) error {
	in := d.in
	pos, bitbuf, bitcnt := d.pos, d.bitbuf, d.bitcnt
	out := d.out
	const litlenMask = 1<<litlenBits - 1
	const distMask = 1<<distBits - 1

	for {
		if cap(out)-len(out) < maxMatch {
			grown := make([]byte, len(out), 2*cap(out)+maxMatch)
			copy(grown, out)
			out = grown
		}

		if pos+8 <= len(in) {
			bitbuf |= load64(in[pos:]) << bitcnt
			pos += int((63 - bitcnt) >> 3)
			bitcnt |= 56
		} else {
			d.pos, d.bitbuf, d.bitcnt = pos, bitbuf, bitcnt
			if !d.refillSlow() {
				return errMalformed
			}
			pos, bitbuf, bitcnt = d.pos, d.bitbuf, d.bitcnt
		}

		e := litlen[bitbuf&litlenMask]
		if entryKind(e) == kindSub {
			bitbuf >>= litlenBits
			bitcnt -= litlenBits
			e = litlen[e>>16+uint32(bitbuf)&(1<<(e>>8&0xf)-1)]
		}
		n := uint(e & 0xff)
		bitbuf >>= n
		bitcnt -= n

		switch entryKind(e) {
		case kindLiteral:
			out = append(out, byte(e>>16))
			continue
		case kindBase:
		case kindEOB:
			d.pos, d.bitbuf, d.bitcnt = pos, bitbuf, bitcnt
			d.out = out
			return nil
		default:
			return errMalformed
		}

		extra := uint(e >> 8 & 0xf)
		length := int(e>>16) + int(bitbuf&(1<<extra-1))
		bitbuf >>= extra
		bitcnt -= extra

		e = dist[bitbuf&distMask]
		if entryKind(e) == kindSub {
			bitbuf >>= distBits
			bitcnt -= distBits
			e = dist[e>>16+uint32(bitbuf)&(1<<(e>>8&0xf)-1)]
		}
		if entryKind(e) != kindBase {
			return errMalformed
		}
		n = uint(e & 0xff)
		bitbuf >>= n
		bitcnt -= n
		extra = uint(e >> 8 & 0xf)
		distance := int(e>>16) + int(bitbuf&(1<<extra-1))
		bitbuf >>= extra
		bitcnt -= extra

		start := len(out) - distance
		if start < 0 {
			return errMalformed
		}
		end := len(out) + length
		if distance >= length {
			out = append(out, out[start:start+length]...)
		} else {
			// Overlapping match: copy the growing pattern in doubling chunks.
			i := len(out)
			out = out[:end]
			for i < end {
				i += copy(out[i:end], out[start:i])
			}
		}
	}
}

// END ALGORITHM

func main() {
	stream, err := os.ReadFile(os.Args[1])
	if err != nil {
		panic(err)
	}

	start := time.Now()
	out, err := inflate(stream)
	elapsed := time.Since(start)

	if err != nil {
		fmt.Println(err)
	} else {
		os.Stdout.Write(out)
	}
	fmt.Fprintf(os.Stderr, "time_ns=%d\n", elapsed.Nanoseconds())
}
