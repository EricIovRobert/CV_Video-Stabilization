export const FILTER_NAMES: Record<string, string> = {
  moving_average: 'Moving average',
  gaussian: 'Gaussian',
  fft_lowpass: 'FFT low-pass',
  kalman_rts: 'Kalman + RTS',
};

export const FILTER_DETAILS: Record<string, string> = {
  moving_average: 'Average of the nearby frames',
  gaussian: 'Weighted average, nearer frames count more',
  fft_lowpass: 'Removes motion faster than the cutoff',
  kalman_rts: 'Kalman filter, forward and backward pass',
};

export function settingsText(parameters: Record<string, number>): string {
  return Object.entries(parameters)
    .map(([name, value]) => `${name} ${value}`)
    .join(', ');
}
