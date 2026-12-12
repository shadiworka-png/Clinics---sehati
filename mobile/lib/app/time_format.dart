/// Plain 12-hour Arabic clock times, e.g. "9:30 صباحاً" or "4:15 مساءً".
///
/// The API sends times as 24-hour "HH:MM" (or "HH:MM:SS"); people in Yemen read
/// them more easily with the words صباحاً / مساءً than with AM/PM.
library;

const _morning = 'صباحاً';
const _evening = 'مساءً';

/// Formats an hour (0-23) and minute as a 12-hour Arabic time.
String clock12(int hour, int minute) {
  final period = hour < 12 ? _morning : _evening;
  final h = hour % 12 == 0 ? 12 : hour % 12;
  return '$h:${minute.toString().padLeft(2, '0')} $period';
}

/// Formats an API time string ("HH:MM" or "HH:MM:SS").
String formatTime(String? hhmm) {
  if (hhmm == null || hhmm.isEmpty) return '';
  final parts = hhmm.split(':');
  final h = int.tryParse(parts[0]);
  final m = parts.length > 1 ? int.tryParse(parts[1]) : 0;
  if (h == null || m == null) return hhmm;
  return clock12(h, m);
}

/// Working hours range, e.g. "8:00 صباحاً – 2:00 مساءً".
String formatTimeRange(String start, String end) =>
    '${formatTime(start)} – ${formatTime(end)}';

/// The time of a moment in Yemen (UTC+3, no daylight saving).
String formatMomentTime(DateTime moment) {
  final aden = moment.toUtc().add(const Duration(hours: 3));
  return clock12(aden.hour, aden.minute);
}
