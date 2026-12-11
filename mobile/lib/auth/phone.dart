/// Yemeni mobile numbers: 9 digits starting with 7. Accepts +967 / 00967 / spaces and
/// Arabic-Indic digits, and returns the 9 local digits, or null if it is not a mobile number.
String? normalizeYemeniMobile(String input) {
  const arabicIndic = '٠١٢٣٤٥٦٧٨٩';
  const persian = '۰۱۲۳۴۵۶۷۸۹';
  final buffer = StringBuffer();
  for (final char in input.split('')) {
    final a = arabicIndic.indexOf(char);
    final p = persian.indexOf(char);
    if (a >= 0) {
      buffer.write(a);
    } else if (p >= 0) {
      buffer.write(p);
    } else if (RegExp(r'\d').hasMatch(char)) {
      buffer.write(char);
    }
  }
  var digits = buffer.toString();
  if (digits.startsWith('00967')) {
    digits = digits.substring(5);
  } else if (digits.startsWith('967') && digits.length == 12) {
    digits = digits.substring(3);
  } else if (digits.startsWith('0') && digits.length == 10) {
    digits = digits.substring(1);
  }
  return RegExp(r'^7\d{8}$').hasMatch(digits) ? digits : null;
}
