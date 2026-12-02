export const FILTER_NAMES: Record<string, string> = {
  moving_average: 'Moving average',
  gaussian: 'Gaussian',
  fft_lowpass: 'FFT low-pass',
  kalman_rts: 'Kalman + RTS',
};

export function settingsText(parameters: Record<string, number>): string {
  return Object.entries(parameters)
    .map(([name, value]) => `${name} ${value}`)
    .join(', ');
}
