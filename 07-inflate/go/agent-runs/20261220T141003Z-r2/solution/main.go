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
	maxCodeLen  = 15  // longest Huffman code DEFLATE allows
	maxSymbols  = 288 // largest alphabet (literal/length)
	maxPrimary  = 10  // largest root-table index width used below
	litPrimary  = 10
	distPrimary = 8
	clenPrimary = 7
	maxMatch    = 258
)

// A table entry packs everything needed to decode one symbol:
//
//	bits 0-7   number of bits the entry consumes
//	bits 8-11  extra-bit count (length/distance) or subtable index width (link)
//	bits 12-15 tag
//	bits 16-31 value: literal byte, length/distance base, or subtable offset
const (
	tagLit  = iota // literal byte (or code-length symbol)
	tagBase        // length or distance base followed by extra bits
	tagEOB         // end of block
	tagSub         // link to a subtable for codes longer than the root width
	tagBad         // unused code or forbidden symbol
)

func mkEntry(value, tag, extra, nbits uint32) uint32 {
	return value<<16 | tag<<12 | extra<<8 | nbits
}

var badEntry = mkEntry(0, tagBad, 0, 0)

var (
	lenBase = [29]uint16{3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31,
		35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258}
	lenExtra = [29]uint8{0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2,
		3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0}
	distBase = [30]uint16{1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193,
		257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577}
	distExtra = [30]uint8{0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6,
		7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13}
	clenOrder = [19]uint8{16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15}
)

func litlenEntry(sym int) uint32 {
	switch {
	case sym < 256:
		return mkEntry(uint32(sym), tagLit, 0, 0)
	case sym == 256:
		return mkEntry(0, tagEOB, 0, 0)
	case sym < 286:
		i := sym - 257
		return mkEntry(uint32(lenBase[i]), tagBase, uint32(lenExtra[i]), 0)
	default:
		return badEntry
	}
}

func distEntry(sym int) uint32 {
	if sym < 30 {
		return mkEntry(uint32(distBase[sym]), tagBase, uint32(distExtra[sym]), 0)
	}
	return badEntry
}

func clenEntry(sym int) uint32 {
	return mkEntry(uint32(sym), tagLit, 0, 0)
}

// huffTable is a two-level lookup table: a root table indexed by the next
// `bits` input bits, followed by subtables for longer codes.
type huffTable struct {
	entries []uint32
	bits    uint
}

func reverseBits(c uint32, n uint) uint32 {
	var r uint32
	for i := uint(0); i < n; i++ {
		r = r<<1 | c&1
		c >>= 1
	}
	return r
}

// build constructs the decoding table for the canonical code given by lengths.
// Over-subscribed codes are rejected; unused codes in incomplete codes decode
// to badEntry.
func (t *huffTable) build(lengths []uint8, primary uint, symEntry func(int) uint32) error {
	var count [maxCodeLen + 1]int
	for _, l := range lengths {
		count[l]++
	}
	count[0] = 0
	left := 1
	for l := 1; l <= maxCodeLen; l++ {
		left = left<<1 - count[l]
		if left < 0 {
			return errMalformed
		}
	}

	var next [maxCodeLen + 1]uint32
	code := uint32(0)
	for l := 1; l <= maxCodeLen; l++ {
		code = (code + uint32(count[l-1])) << 1
		next[l] = code
	}

	rootSize := uint32(1) << primary
	mask := rootSize - 1
	var rev [maxSymbols]uint32
	var subBits [1 << maxPrimary]uint8
	for sym, l := range lengths {
		if l == 0 {
			continue
		}
		r := reverseBits(next[l], uint(l))
		next[l]++
		rev[sym] = r
		if uint(l) > primary {
			p := r & mask
			if s := l - uint8(primary); s > subBits[p] {
				subBits[p] = s
			}
		}
	}

	var subOff [1 << maxPrimary]uint32
	size := rootSize
	for p := uint32(0); p < rootSize; p++ {
		if subBits[p] != 0 {
			subOff[p] = size
			size += 1 << subBits[p]
		}
	}

	if cap(t.entries) < int(size) {
		t.entries = make([]uint32, size)
	} else {
		t.entries = t.entries[:size]
	}
	entries := t.entries
	for i := range entries {
		entries[i] = badEntry
	}
	for p := uint32(0); p < rootSize; p++ {
		if subBits[p] != 0 {
			entries[p] = mkEntry(subOff[p], tagSub, uint32(subBits[p]), uint32(primary))
		}
	}

	for sym, l := range lengths {
		if l == 0 {
			continue
		}
		e := symEntry(sym)
		r := rev[sym]
		if uint(l) <= primary {
			e |= uint32(l)
			for i := r; i < rootSize; i += 1 << l {
				entries[i] = e
			}
		} else {
			sl := uint32(l) - uint32(primary)
			e |= sl
			p := r & mask
			end := subOff[p] + 1<<subBits[p]
			for i := subOff[p] + r>>primary; i < end; i += 1 << sl {
				entries[i] = e
			}
		}
	}
	t.bits = primary
	return nil
}

var fixedLit, fixedDist *huffTable

func fixedTables() (*huffTable, *huffTable) {
	if fixedLit == nil {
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
		lit := &huffTable{}
		_ = lit.build(lengths[:], litPrimary, litlenEntry)
		var dl [32]uint8
		for i := range dl {
			dl[i] = 5
		}
		dist := &huffTable{}
		_ = dist.build(dl[:], distPrimary, distEntry)
		fixedLit, fixedDist = lit, dist
	}
	return fixedLit, fixedDist
}

func le64(b []byte) uint64 {
	_ = b[7]
	return uint64(b[0]) | uint64(b[1])<<8 | uint64(b[2])<<16 | uint64(b[3])<<24 |
		uint64(b[4])<<32 | uint64(b[5])<<40 | uint64(b[6])<<48 | uint64(b[7])<<56
}

type decoder struct {
	in      []byte
	pos     int    // next input byte not yet loaded into bitbuf
	bitbuf  uint64 // LSB-first bit buffer; bits above nbits are zero or the next real byte
	nbits   uint
	phantom int // zero bytes loaded past the end of the input
	out     []byte

	lit, dist, clen huffTable
}

// refill tops up the bit buffer to at least 56 bits. Past the end of input it
// loads zero bytes and counts them; consuming any of them is a truncation error
// caught by overrun.
func (d *decoder) refill() {
	if d.pos+8 <= len(d.in) {
		d.bitbuf |= le64(d.in[d.pos:]) << d.nbits
		d.pos += int((63 - d.nbits) >> 3)
		d.nbits |= 56
		return
	}
	for d.nbits <= 56 {
		if d.pos < len(d.in) {
			d.bitbuf |= uint64(d.in[d.pos]) << d.nbits
			d.pos++
		} else {
			d.phantom++
		}
		d.nbits += 8
	}
}

// overrun reports whether bits past the end of the input have been consumed.
func (d *decoder) overrun() bool {
	return d.phantom > 0 && int(d.nbits) < d.phantom*8
}

func (d *decoder) readBits(n uint) (uint32, error) {
	if d.nbits < n {
		d.refill()
	}
	v := uint32(d.bitbuf & (1<<n - 1))
	d.bitbuf >>= n
	d.nbits -= n
	if d.overrun() {
		return 0, errMalformed
	}
	return v, nil
}

// decodeSym decodes one symbol with t and returns its table entry.
func (d *decoder) decodeSym(t *huffTable) (uint32, error) {
	if d.nbits < maxCodeLen {
		d.refill()
	}
	e := t.entries[d.bitbuf&(1<<t.bits-1)]
	if (e>>12)&0xf == tagSub {
		d.bitbuf >>= t.bits
		d.nbits -= t.bits
		e = t.entries[(e>>16)+uint32(d.bitbuf&(1<<((e>>8)&0xf)-1))]
	}
	n := uint(e & 0xff)
	d.bitbuf >>= n
	d.nbits -= n
	if (e>>12)&0xf == tagBad || d.overrun() {
		return 0, errMalformed
	}
	return e, nil
}

func growOut(out []byte, need int) []byte {
	newCap := 2 * cap(out)
	if newCap < len(out)+need {
		newCap = len(out) + need
	}
	nb := make([]byte, len(out), newCap)
	copy(nb, out)
	return nb
}

func (d *decoder) storedBlock() error {
	// Discard the bits up to the byte boundary, then hand the whole bytes
	// still sitting in the bit buffer back to the input.
	d.bitbuf >>= d.nbits & 7
	d.nbits &^= 7
	buffered := int(d.nbits/8) - d.phantom
	if buffered < 0 {
		return errMalformed
	}
	d.pos -= buffered
	d.bitbuf, d.nbits, d.phantom = 0, 0, 0

	in, pos := d.in, d.pos
	if len(in)-pos < 4 {
		return errMalformed
	}
	n := int(in[pos]) | int(in[pos+1])<<8
	nn := int(in[pos+2]) | int(in[pos+3])<<8
	if n != ^nn&0xffff {
		return errMalformed
	}
	pos += 4
	if len(in)-pos < n {
		return errMalformed
	}
	d.out = append(d.out, in[pos:pos+n]...)
	d.pos = pos + n
	return nil
}

func (d *decoder) readDynamicTables() error {
	v, err := d.readBits(14)
	if err != nil {
		return err
	}
	hlit := int(v&0x1f) + 257
	hdist := int((v>>5)&0x1f) + 1
	hclen := int(v>>10) + 4

	var clens [19]uint8
	for i := 0; i < hclen; i++ {
		l, err := d.readBits(3)
		if err != nil {
			return err
		}
		clens[clenOrder[i]] = uint8(l)
	}
	if err := d.clen.build(clens[:], clenPrimary, clenEntry); err != nil {
		return err
	}

	var lengths [maxSymbols + 32]uint8
	total := hlit + hdist
	for i := 0; i < total; {
		e, err := d.decodeSym(&d.clen)
		if err != nil {
			return err
		}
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
			r, err := d.readBits(2)
			if err != nil {
				return err
			}
			rep, val = 3+int(r), lengths[i-1]
		case 17:
			r, err := d.readBits(3)
			if err != nil {
				return err
			}
			rep = 3 + int(r)
		default:
			r, err := d.readBits(7)
			if err != nil {
				return err
			}
			rep = 11 + int(r)
		}
		if i+rep > total {
			return errMalformed
		}
		for end := i + rep; i < end; i++ {
			lengths[i] = val
		}
	}

	if err := d.lit.build(lengths[:hlit], litPrimary, litlenEntry); err != nil {
		return err
	}
	return d.dist.build(lengths[hlit:total], distPrimary, distEntry)
}

// huffmanBlock decodes compressed data with the given tables up to and
// including the end-of-block symbol. This is the hot loop, so the decoder
// state is kept in locals.
func (d *decoder) huffmanBlock(lt, dt *huffTable) error {
	in, pos, bitbuf, nbits := d.in, d.pos, d.bitbuf, d.nbits
	out := d.out
	lents, lbits := lt.entries, lt.bits
	lmask := uint64(1)<<lbits - 1
	dents, dbits := dt.entries, dt.bits
	dmask := uint64(1)<<dbits - 1

	for {
		// One length/distance pair needs at most 15+5+15+13 = 48 bits.
		if nbits < 48 {
			if pos+8 <= len(in) {
				bitbuf |= le64(in[pos:]) << nbits
				pos += int((63 - nbits) >> 3)
				nbits |= 56
			} else {
				d.pos, d.bitbuf, d.nbits = pos, bitbuf, nbits
				if d.overrun() {
					return errMalformed
				}
				d.refill()
				pos, bitbuf, nbits = d.pos, d.bitbuf, d.nbits
			}
		}
		if cap(out)-len(out) < maxMatch {
			out = growOut(out, maxMatch)
		}

		e := lents[bitbuf&lmask]
		if (e>>12)&0xf == tagSub {
			bitbuf >>= lbits
			nbits -= lbits
			e = lents[(e>>16)+uint32(bitbuf&(1<<((e>>8)&0xf)-1))]
		}
		n := uint(e & 0xff)
		bitbuf >>= n
		nbits -= n

		switch (e >> 12) & 0xf {
		case tagLit:
			out = append(out, byte(e>>16))

		case tagBase:
			extra := uint((e >> 8) & 0xf)
			length := int(e>>16) + int(bitbuf&(1<<extra-1))
			bitbuf >>= extra
			nbits -= extra

			e = dents[bitbuf&dmask]
			if (e>>12)&0xf == tagSub {
				bitbuf >>= dbits
				nbits -= dbits
				e = dents[(e>>16)+uint32(bitbuf&(1<<((e>>8)&0xf)-1))]
			}
			n = uint(e & 0xff)
			bitbuf >>= n
			nbits -= n
			if (e>>12)&0xf != tagBase {
				return errMalformed
			}
			extra = uint((e >> 8) & 0xf)
			dist := int(e>>16) + int(bitbuf&(1<<extra-1))
			bitbuf >>= extra
			nbits -= extra

			w := len(out)
			if dist > w {
				return errMalformed
			}
			out = out[:w+length]
			src := w - dist
			if dist >= length {
				copy(out[w:], out[src:src+length])
			} else {
				// Overlapping copy: each pass doubles the replicated run.
				for i, end := w, w+length; i < end; {
					i += copy(out[i:end], out[src:i])
				}
			}

		case tagEOB:
			d.pos, d.bitbuf, d.nbits = pos, bitbuf, nbits
			d.out = out
			if d.overrun() {
				return errMalformed
			}
			return nil

		default:
			return errMalformed
		}
	}
}

// inflate returns the decompressed bytes, or errMalformed if the stream is malformed.
func inflate(stream []byte) ([]byte, error) {
	d := &decoder{in: stream, out: make([]byte, 0, 4*len(stream)+1<<16)}
	for {
		hdr, err := d.readBits(3)
		if err != nil {
			return nil, err
		}
		switch hdr >> 1 {
		case 0:
			err = d.storedBlock()
		case 1:
			lit, dist := fixedTables()
			err = d.huffmanBlock(lit, dist)
		case 2:
			if err = d.readDynamicTables(); err == nil {
				err = d.huffmanBlock(&d.lit, &d.dist)
			}
		default:
			err = errMalformed
		}
		if err != nil {
			return nil, err
		}
		if hdr&1 != 0 {
			return d.out, nil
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
