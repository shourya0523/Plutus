export function ModeBanner() {
  return (
    <div className="bg-amber-500 text-black text-sm font-medium px-4 py-2 text-center">
      Operating mode: BACKTEST · LIVE disabled · broker_write=false · propose/simulate only
    </div>
  );
}
