/// <reference lib="webworker" />
// AudioWorklet processor: mono downmix -> band-limited resample to 16 kHz -> PCM16 frames of 100 ms.
// It only does cheap DSP; no network and no inference ever happen in the audio callback.
import { SincResampler, floatToInt16 } from './resampler'

declare const sampleRate: number
declare function registerProcessor(name: string, ctor: any): void
declare class AudioWorkletProcessor {
  readonly port: MessagePort
}

const TARGET_RATE = 16000
const FRAME = 1600 // 100 ms at 16 kHz

class PcmCaptureProcessor extends AudioWorkletProcessor {
  private resampler = new SincResampler(sampleRate, TARGET_RATE)
  private frame = new Int16Array(FRAME)
  private fill = 0
  private levelAcc = 0
  private levelN = 0
  private peak = 0

  process(inputs: Float32Array[][]): boolean {
    const chans = inputs[0]
    if (!chans || chans.length === 0 || !chans[0]) return true
    const n = chans[0].length
    const mono = new Float32Array(n)
    for (const ch of chans) for (let i = 0; i < n; i++) mono[i] += ch[i] / chans.length
    for (let i = 0; i < n; i++) {
      const a = Math.abs(mono[i])
      this.levelAcc += mono[i] * mono[i]
      if (a > this.peak) this.peak = a
    }
    this.levelN += n
    const pcm = floatToInt16(this.resampler.process(mono))
    let off = 0
    while (off < pcm.length) {
      const take = Math.min(FRAME - this.fill, pcm.length - off)
      this.frame.set(pcm.subarray(off, off + take), this.fill)
      this.fill += take
      off += take
      if (this.fill === FRAME) {
        const rms = Math.sqrt(this.levelAcc / Math.max(1, this.levelN))
        this.port.postMessage({ type: 'frame', pcm: this.frame.buffer, rms, peak: this.peak }, [this.frame.buffer])
        this.frame = new Int16Array(FRAME)
        this.fill = 0
        this.levelAcc = 0
        this.levelN = 0
        this.peak = 0
      }
    }
    return true
  }
}

registerProcessor('pcm-capture', PcmCaptureProcessor)
