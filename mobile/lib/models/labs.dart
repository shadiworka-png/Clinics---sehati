/// Lab orders and results as the patient sees them (Phase 5). Never cached on the phone.
library;

import 'prescriptions.dart' show ltr;

final _arabic = RegExp('[\u0600-\u06FF]');

/// Numbers with Latin units ("5.2 mmol/L", "70 – 110 mg/dL") read left to right inside
/// Arabic text; Arabic results ("سلبي") stay as they are.
String measure(String text) =>
    text.isEmpty || _arabic.hasMatch(text) ? text : ltr(text);

class LabTestBrief {
  const LabTestBrief(this.code, this.nameAr, this.unit, this.reference);
  factory LabTestBrief.fromJson(Map<String, dynamic> j) {
    final text = (j['normal_text'] as String?) ?? '';
    final unit = (j['unit'] as String?) ?? '';
    // "12.000" -> "12", "17.500" -> "17.5"
    String fmt(Object? v) => v == null
        ? ''
        : '$v'.contains('.')
        ? '$v'.replaceFirst(RegExp(r'0+$'), '').replaceFirst(RegExp(r'\.$'), '')
        : '$v';
    final low = fmt(j['low']);
    final high = fmt(j['high']);
    final range = text.isNotEmpty
        ? text
        : low.isNotEmpty && high.isNotEmpty
        ? '$low – $high'
        : high.isNotEmpty
        ? '< $high'
        : low.isNotEmpty
        ? '> $low'
        : '';
    return LabTestBrief(
      j['code'] as String,
      j['name_ar'] as String,
      unit,
      measure(range.isEmpty || text.isNotEmpty ? range : '$range $unit'.trim()),
    );
  }
  final String code;
  final String nameAr;
  final String unit;
  final String reference;
}

class LabItem {
  const LabItem(this.id, this.test, this.value, this.flag);
  factory LabItem.fromJson(Map<String, dynamic> j) => LabItem(
    j['id'] as int,
    LabTestBrief.fromJson(j['test'] as Map<String, dynamic>),
    j['value'] as String?,
    (j['flag'] as String?) ?? '',
  );
  final int id;
  final LabTestBrief test;
  final String? value;
  final String flag;
  bool get abnormal => flag == 'low' || flag == 'high';
}

class LabOrder {
  const LabOrder({
    required this.id,
    required this.code,
    required this.status,
    required this.urgent,
    required this.doctor,
    required this.facility,
    required this.lab,
    required this.items,
    required this.total,
    required this.createdAt,
    required this.corrected,
  });
  factory LabOrder.fromJson(Map<String, dynamic> j) => LabOrder(
    id: j['id'] as int,
    code: j['code'] as String,
    status: j['status'] as String,
    urgent: j['priority'] == 'urgent',
    doctor: ((j['doctor'] as Map?)?['full_name'] as String?) ?? '',
    facility: ((j['facility'] as Map?)?['name'] as String?) ?? '',
    lab: (j['lab'] as Map?)?['name'] as String?,
    items: [
      for (final i in (j['items'] as List? ?? const []))
        LabItem.fromJson(i as Map<String, dynamic>),
    ],
    total: j['total'] as int?,
    createdAt: DateTime.parse(j['created_at'] as String),
    corrected: j['corrected_at'] != null,
  );
  final int id;
  final String code;
  final String status;
  final bool urgent;
  final String doctor;
  final String facility;
  final String? lab;
  final List<LabItem> items;
  final int? total;
  final DateTime createdAt;
  final bool corrected;

  bool get open => status == 'ordered';
  bool get cancellable => status == 'ordered' || status == 'received';
  bool get ready => status == 'ready';
}

class LabChoice {
  const LabChoice(
    this.id,
    this.name,
    this.district,
    this.address,
    this.total,
    this.hours,
  );
  factory LabChoice.fromJson(Map<String, dynamic> j) => LabChoice(
    j['id'] as int,
    j['name'] as String,
    (j['district'] as String?) ?? '',
    (j['address'] as String?) ?? '',
    j['total'] as int,
    j['turnaround_hours'] as int,
  );
  final int id;
  final String name;
  final String district;
  final String address;
  final int total;
  final int hours;
}
