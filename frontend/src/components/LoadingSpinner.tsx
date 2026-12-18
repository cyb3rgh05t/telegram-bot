interface LoadingSpinnerProps {
  message?: string;
}

// Pulsing radar rings (same loader as the other panels)
export default function LoadingSpinner({
  message = "Loading...",
}: LoadingSpinnerProps) {
  return (
    <div className="flex flex-col items-center justify-center py-24 px-4">
      <div className="relative w-12 h-12 mb-6">
        <div className="absolute inset-0 border border-theme-primary rounded-full ring-pulse-1"></div>
        <div className="absolute inset-1 border border-theme-primary rounded-full ring-pulse-2"></div>
        <div className="absolute inset-2 border border-theme-primary rounded-full ring-pulse-3"></div>
      </div>
      <p className="text-sm text-theme-text-muted">{message}</p>
    </div>
  );
}
