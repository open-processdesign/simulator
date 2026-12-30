// ZIP32 framing for OOXML parts. The browser supplies raw DEFLATE.
const crcTable = new Uint32Array(256).map((_, byte) => {
  let crc = byte;
  for (let bit = 0; bit < 8; bit++) crc = (crc >>> 1) ^ (crc & 1 ? 0xedb88320 : 0);
  return crc;
});

export async function zip(files: Record<string, string>, declaration: string, type: string) {
  const encoder = new TextEncoder();
  const parts: BlobPart[] = [];
  const central: ArrayBuffer[] = [];
  let offset = 0;
  let directorySize = 0;
  for (const [name, xml] of Object.entries(files)) {
    const path = encoder.encode(name);
    const bytes = encoder.encode(declaration + xml);
    let crc = 0xffffffff;
    for (const byte of bytes) crc = (crc >>> 8) ^ crcTable[(crc ^ byte) & 0xff];
    crc ^= 0xffffffff;
    const raw = new Blob([bytes]).stream().pipeThrough(new CompressionStream("deflate-raw"));
    const packed = await new Response(raw).arrayBuffer();
    const local = new DataView(new ArrayBuffer(30 + path.length));
    local.setUint32(0, 0x04034b50, true);
    local.setUint16(4, 20, true);
    local.setUint16(8, 8, true);
    local.setUint16(12, 33, true); // 1980-01-01, the minimum DOS date.
    local.setUint32(14, crc, true);
    local.setUint32(18, packed.byteLength, true);
    local.setUint32(22, bytes.length, true);
    local.setUint16(26, path.length, true);
    new Uint8Array(local.buffer, 30).set(path);
    const entry = new DataView(new ArrayBuffer(46 + path.length));
    entry.setUint32(0, 0x02014b50, true);
    entry.setUint16(4, 20, true);
    new Uint8Array(entry.buffer, 6, 22).set(new Uint8Array(local.buffer, 4, 22));
    entry.setUint16(28, path.length, true);
    entry.setUint32(42, offset, true);
    new Uint8Array(entry.buffer, 46).set(path);
    central.push(entry.buffer);
    directorySize += entry.byteLength;
    parts.push(local.buffer, packed);
    offset += local.byteLength + packed.byteLength;
    if (offset + directorySize >= 0xffffffff || central.length > 65535) throw new Error("XLSX ZIP32 limit");
  }
  const end = new DataView(new ArrayBuffer(22));
  end.setUint32(0, 0x06054b50, true);
  end.setUint16(8, central.length, true);
  end.setUint16(10, central.length, true);
  end.setUint32(12, directorySize, true);
  end.setUint32(16, offset, true);
  return new Blob([...parts, ...central, end.buffer], { type });
}
