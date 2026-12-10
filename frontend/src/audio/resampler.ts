/**
 * Streaming band-limited resampler (windowed-sinc, Blackman window).
 *
 * Real sample-rate conversion: each output sample is a low-pass filtered interpolation of the input
 * (cutoff 0.45 * outRate, i.e. 7.2 kHz for 16 kHz output), so content above the new Nyquist is
 * removed instead of aliasing. Used inside the AudioWorklet (48/44.1 kHz mic -> 16 kHz).
 */
export class SincResampler {
  readonly ratio: number
  private readonly half: number
  private readonly fc: number
  private buf: Float32Array
  private bufLen = 0
  private pos: number // position of the next output sample, in input-sample coordinates relative to buf[0]

  constructor(readonly inRate: number, readonly outRate: number, halfTaps = 24) {
    this.ratio = inRate / outRate
    // widen the kernel when downsampling so the filter spans the same time
    this.half = Math.ceil(halfTaps * Math.max(1, this.ratio))
    this.fc = (0.45 * Math.min(inRate, outRate)) / inRate // cycles per input sample
    this.buf = new Float32Array(8192)
    this.pos = this.half // need `half` samples of history before the first output
    this.push(new Float32Array(this.half)) // zero history
    this.pos = this.half
  }

  private push(x: Float32Array) {
    if (this.bufLen + x.length > this.buf.length) {
      const nb = new Float32Array(Math.max(this.buf.length * 2, this.bufLen + x.length))
      nb.set(this.buf.subarray(0, this.bufLen))
      this.buf = nb
    }
    this.buf.set(x, this.bufLen)
    this.bufLen += x.length
  }

  private kernel(d: number): number {
    // windowed sinc, d in input samples
    const x = 2 * this.fc * d
    const sinc = Math.abs(x) < 1e-9 ? 1 : Math.sin(Math.PI * x) / (Math.PI * x)
    const w = d / (this.half + 1)
    const blackman = 0.42 + 0.5 * Math.cos(Math.PI * w) + 0.08 * Math.cos(2 * Math.PI * w)
    return 2 * this.fc * sinc * blackman
  }

  process(input: Float32Array): Float32Array {
    if (this.inRate === this.outRate) return input.slice()
    this.push(input)
    const out: number[] = []
    while (this.pos + this.half < this.bufLen) {
      const center = Math.floor(this.pos)
      const frac = this.pos - center
      let acc = 0
      for (let k = -this.half + 1; k <= this.half; k++) {
        acc += this.buf[center + k] * this.kernel(k - frac)
      }
      out.push(acc)
      this.pos += this.ratio
    }
    // drop consumed input, keep history for the next block
    const drop = Math.max(0, Math.floor(this.pos) - this.half)
    if (drop > 0) {
      this.buf.copyWithin(0, drop, this.bufLen)
      this.bufLen -= drop
      this.pos -= drop
    }
    return Float32Array.from(out)
  }
}

export function floatToInt16(x: Float32Array): Int16Array {
  const out = new Int16Array(x.length)
  for (let i = 0; i < x.length; i++) {
    const s = Math.max(-1, Math.min(1, x[i]))
    out[i] = s < 0 ? s * 0x8000 : s * 0x7fff
  }
  return out
}
