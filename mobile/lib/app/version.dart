/// Compares dotted versions such as `1.2.10` part by part, as numbers.
/// Missing parts count as 0, and anything after `+` or `-` is ignored.
int compareVersions(String a, String b) {
  List<int> parts(String v) => v
      .trim()
      .split(RegExp('[+-]'))
      .first
      .split('.')
      .map((p) => int.tryParse(p) ?? 0)
      .toList();
  final x = parts(a);
  final y = parts(b);
  for (var i = 0; i < x.length || i < y.length; i++) {
    final left = i < x.length ? x[i] : 0;
    final right = i < y.length ? y[i] : 0;
    if (left != right) return left < right ? -1 : 1;
  }
  return 0;
}

/// True when [current] is below [minimum]. A blank minimum never blocks.
bool isBelow(String current, String? minimum) =>
    minimum != null &&
    minimum.trim().isNotEmpty &&
    compareVersions(current, minimum) < 0;
