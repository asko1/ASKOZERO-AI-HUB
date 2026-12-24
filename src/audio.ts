/** Convert a browser-recorded audio blob into mono 16 kHz PCM WAV for whisper.cpp. */
export async function audioBlobToWavBase64(blob: Blob): Promise<string> {
  if (!blob.size) throw new Error("Микрофон не записал аудио.");
  const AudioContextCtor = window.AudioContext;
  if (!AudioContextCtor) throw new Error("В этом WebView недоступна обработка аудио.");

  const context = new AudioContextCtor();
  try {
    const decoded = await context.decodeAudioData(await blob.arrayBuffer());
    const targetRate = 16_000;
    if (!decoded.length || !Number.isFinite(decoded.duration) || decoded.duration <= 0) {
      throw new Error("В записи не обнаружен звук.");
    }
    const outputLength = Math.max(1, Math.floor(decoded.duration * targetRate));
    const wavSizeBytes = 44 + outputLength * 2;
    // Match the native IPC guard before allocating and base64-encoding the WAV.
    if (wavSizeBytes > 64 * 1024 * 1024) {
      throw new Error("Запись слишком длинная для одного распознавания. Остановите запись и отправьте речь несколькими фрагментами.");
    }
    const mono = new Float32Array(outputLength);
    const sourceChannels = Array.from({ length: decoded.numberOfChannels }, (_, index) => decoded.getChannelData(index));

    // Average channels first, then linearly resample to 16 kHz.
    const sourceRate = decoded.sampleRate;
    for (let i = 0; i < outputLength; i += 1) {
      const position = (i * sourceRate) / targetRate;
      const left = Math.min(Math.floor(position), decoded.length - 1);
      const right = Math.min(left + 1, decoded.length - 1);
      const fraction = position - left;
      let value = 0;
      for (const channel of sourceChannels) {
        value += channel[left] * (1 - fraction) + channel[right] * fraction;
      }
      mono[i] = value / sourceChannels.length;
    }

    const wav = new ArrayBuffer(wavSizeBytes);
    const view = new DataView(wav);
    const writeText = (offset: number, value: string) => {
      for (let i = 0; i < value.length; i += 1) view.setUint8(offset + i, value.charCodeAt(i));
    };
    writeText(0, "RIFF");
    view.setUint32(4, 36 + outputLength * 2, true);
    writeText(8, "WAVE");
    writeText(12, "fmt ");
    view.setUint32(16, 16, true);
    view.setUint16(20, 1, true);
    view.setUint16(22, 1, true);
    view.setUint32(24, targetRate, true);
    view.setUint32(28, targetRate * 2, true);
    view.setUint16(32, 2, true);
    view.setUint16(34, 16, true);
    writeText(36, "data");
    view.setUint32(40, outputLength * 2, true);

    for (let i = 0; i < outputLength; i += 1) {
      const sample = Math.max(-1, Math.min(1, mono[i]));
      view.setInt16(44 + i * 2, sample < 0 ? sample * 0x8000 : sample * 0x7fff, true);
    }

    const bytes = new Uint8Array(wav);
    let binary = "";
    const chunkSize = 0x8000;
    for (let offset = 0; offset < bytes.length; offset += chunkSize) {
      binary += String.fromCharCode(...bytes.subarray(offset, Math.min(offset + chunkSize, bytes.length)));
    }
    return btoa(binary);
  } finally {
    await context.close().catch(() => undefined);
  }
}
