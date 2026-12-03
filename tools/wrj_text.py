"""WRJ's Korean font encoding, established from SGM.COM's index calculation.

The font contains 4096 bytes of Latin glyphs, then 32-byte glyphs in a
96-column Korean code-page grid. SGM's SJIS mode uses 189 cells per lead.
Code 8140 is an empty padding cell, not CP949's extension at A1A0.
"""


def decode(data):
    out = []
    pos = 0
    while pos < len(data):
        high = data[pos]
        if high >= 0x80:
            if pos+1 == len(data):
                raise UnicodeError('Truncated WRJ code')
            low = data[pos+1]
            index = (high-0x81)*189+low-0x40
            if index == 0:
                out.append('　')
            else:
                out.append(bytes((0xa1+index//96, 0xa0+index%96)).decode('cp949'))
            pos += 2
        else:
            out.append(chr(high))
            pos += 1
    return ''.join(out)


def encode(text):
    out = bytearray()
    for char in text:
        if ord(char) < 128:
            out.append(ord(char))
        else:
            high, low = char.encode('cp949')
            index = (high-0xa1)*96+low-0xa0
            out.extend((0x81+index//189, 0x40+index%189))
    return bytes(out)
