import { describe, it, expect } from 'vitest'
import { SincResampler, floatToInt16 } from '@/audio/resampler'

function tone(freq: number, rate: number, seconds: number) {
  const n = Math.round(rate * seconds)
  return Float32Array.from({ length: n }, (_, i) => 0.5 * Math.sin((2 * Math.PI * freq * i) / rate))
}
function rms(x: Float32Array) {
  return Math.sqrt(x.reduce((a, v) => a + v * v, 0) / x.length)
}
function dominantHz(x: Float32Array, rate: number) {
  // zero-crossing estimate
  let z = 0
  for (let i = 1; i < x.length; i++) if (x[i - 1] < 0 && x[i] >= 0) z++
  return (z * rate) / x.length
}
function streamed(r: SincResampler, x: Float32Array, block = 128) {
  const out: number[] = []
  for (let i = 0; i < x.length; i += block) out.push(...r.process(x.subarray(i, i + block)))
  return Float32Array.from(out)
}

describe('SincResampler (AudioWorklet resampler)', () => {
  it('48 kHz -> 16 kHz keeps a 1 kHz tone at 1 kHz and the right length', () => {
    const y = streamed(new SincResampler(48000, 16000), tone(1000, 48000, 1))
    expect(Math.abs(y.length - 16000)).toBeLessThan(100)
    expect(dominantHz(y.subarray(500), 16000)).toBeGreaterThan(980)
    expect(dominantHz(y.subarray(500), 16000)).toBeLessThan(1020)
    expect(rms(y.subarray(500))).toBeGreaterThan(0.3)
  })
  it('removes content above the new Nyquist instead of aliasing it', () => {
    const y = streamed(new SincResampler(48000, 16000), tone(11000, 48000, 1))
    expect(rms(y.subarray(500))).toBeLessThan(0.02)
  })
  it('handles 44.1 kHz (non-integer ratio)', () => {
    const y = streamed(new SincResampler(44100, 16000), tone(440, 44100, 1), 128)
    expect(Math.abs(y.length - 16000)).toBeLessThan(100)
    expect(dominantHz(y.subarray(500), 16000)).toBeCloseTo(440, -1)
  })
  it('floatToInt16 clips and scales', () => {
    expect(Array.from(floatToInt16(Float32Array.from([0, 1, -1, 2])))).toEqual([0, 32767, -32768, 32767])
  })
})
