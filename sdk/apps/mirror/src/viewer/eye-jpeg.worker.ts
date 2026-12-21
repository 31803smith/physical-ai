// The lamp's eye's pictures made JPEGs off the page's own thread (eye.ts, the performance pass): the pixels as the GPU
// gives them (bottom row first), turned the right way up, drawn and encoded here, and sent back as base64 for camera/jpeg.
// On the page these took about a twelfth of a slow computer's time, between the room's frames.

type Ask = { id: number; pixels: ArrayBuffer; wide: number; high: number; quality: number };

let canvas: OffscreenCanvas | null = null;

self.onmessage = async (event: MessageEvent<Ask>) => {
  const { id, pixels, wide, high, quality } = event.data;
  try {
    if (!canvas || canvas.width !== wide || canvas.height !== high) canvas = new OffscreenCanvas(wide, high);
    const context = canvas.getContext('2d');
    if (!context) throw new Error('no 2d context');
    const from = new Uint8ClampedArray(pixels), image = new ImageData(wide, high), row = wide * 4;
    for (let y = 0; y < high; y += 1) image.data.set(from.subarray((high - 1 - y) * row, (high - y) * row), y * row);
    context.putImageData(image, 0, 0);
    const blob = await canvas.convertToBlob({ type: 'image/jpeg', quality });
    const bytes = new Uint8Array(await blob.arrayBuffer());
    let text = '';
    for (let i = 0; i < bytes.length; i += 0x8000) text += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
    (self as unknown as Worker).postMessage({ id, data: btoa(text), pixels }, [pixels]);
  } catch (error) {
    (self as unknown as Worker).postMessage({ id, error: String(error), pixels }, [pixels]);
  }
};
