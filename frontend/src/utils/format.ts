export const fmtHour = (iso: string) => {
  const d = new Date(iso.length === 16 ? iso + ":00" : iso);
  return d.toLocaleTimeString([], { hour: "numeric" });
};
export const fmtTime = (iso: string) => {
  const d = new Date(iso.length === 16 ? iso + ":00" : iso);
  return d.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
};
export const fmtDay = (date: string) => new Date(date + "T12:00:00").toLocaleDateString([], { weekday: "short", day: "numeric", month: "short" });
export const fmtDateTime = (iso: string) => new Date(iso).toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
export const fmt12 = (hhmm: string) => {
  const [h, m] = hhmm.split(":").map(Number);
  const d = new Date(); d.setHours(h, m);
  return d.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
};
export const money = (v: number, currency = "INR") => {
  try { return new Intl.NumberFormat(undefined, { style: "currency", currency, maximumFractionDigits: 0 }).format(v); }
  catch { return `${currency} ${Math.round(v)}`; }
};
export const relTime = (iso: string) => {
  const diff = (Date.now() - new Date(iso).getTime()) / 1000;
  if (diff < 60) return "just now";
  if (diff < 3600) return `${Math.floor(diff / 60)} min ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)} h ago`;
  return `${Math.floor(diff / 86400)} d ago`;
};

export const MODE_LABELS: Record<string, string> = {
  car_petrol: "Petrol car", car_diesel: "Diesel car", car_cng: "CNG car", car_ev: "Electric car", motorcycle: "Motorcycle",
  scooter_ev: "Electric scooter", auto_rickshaw: "Auto-rickshaw", bus: "Bus", metro: "Metro", train: "Train",
  carpool: "Carpool", bicycle: "Bicycle", walk: "Walking", work_from_home: "Work from home",
};
export const FUEL_LABELS: Record<string, string> = {
  lpg: "LPG", piped_gas: "Piped natural gas", induction: "Induction", electric: "Electric stove", biomass: "Wood / biomass",
  kerosene: "Kerosene", coal: "Coal", other: "Other",
};
export const ACTIVITY_LABELS: Record<string, string> = {
  walking: "Walking", jogging: "Jogging", cycling: "Cycling", yoga: "Outdoor yoga", sports: "Sports", kids_play: "Kids' outdoor play",
  gardening: "Gardening", none: "None",
};
export const AGE_LABELS: Record<string, string> = { child: "Child", adult: "Adult", older_adult: "Older adult" };
