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

// Screen names for parameters; the API keeps the code names
export const PARAMETER_NAMES: Record<string, string> = {
  process_var: 'Camera motion (Q)',
  meas_var: 'Measurement noise (R)',
};

export const PARAMETER_HINTS: Record<string, string> = {
  process_var: 'Higher: follows the camera more, less smooth',
  meas_var: 'Higher: trusts the camera less, smoother',
};

export function settingsText(parameters: Record<string, number>): string {
  return Object.entries(parameters)
    .map(([name, value]) => `${PARAMETER_NAMES[name] ?? name} ${value}`)
    .join(', ');
}
