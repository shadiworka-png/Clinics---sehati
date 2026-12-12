/// Prescriptions as the patient sees them (Phase 6). Never cached on the phone.
library;

/// Isolates a left-to-right strength ("500 mg") inside Arabic text.
String ltr(String text) => text.isEmpty ? '' : '\u2066$text\u2069';

class RxItem {
  const RxItem({
    required this.id,
    required this.drugId,
    required this.drug,
    required this.dose,
    required this.quantity,
    required this.dispensed,
    required this.instructions,
  });
  factory RxItem.fromJson(Map<String, dynamic> j) {
    final d = j['drug'] as Map<String, dynamic>;
    return RxItem(
      id: j['id'] as int,
      drugId: d['id'] as int,
      drug: [
        d['name_ar'] as String,
        (d['form'] as String?) ?? '',
        ltr((d['strength'] as String?) ?? ''),
      ].where((s) => s.isNotEmpty).join(' · '),
      dose: [
        j['dose'] as String,
        j['frequency'] as String,
        (j['duration'] as String?) ?? '',
      ].where((s) => s.isNotEmpty).join(' · '),
      quantity: j['quantity'] as int,
      dispensed: j['dispensed'] as int,
      instructions: (j['instructions'] as String?) ?? '',
    );
  }
  final int id;
  final int drugId;
  final String drug;
  final String dose;
  final int quantity;
  final int dispensed;
  final String instructions;
  int get due => quantity - dispensed;
}

class Prescription {
  const Prescription({
    required this.id,
    required this.code,
    required this.status,
    required this.doctor,
    required this.facility,
    required this.items,
    required this.dispensedAt,
    required this.issuedAt,
    required this.validUntil,
  });
  factory Prescription.fromJson(Map<String, dynamic> j) => Prescription(
    id: j['id'] as int,
    code: j['code'] as String,
    status: j['status'] as String,
    doctor: ((j['doctor'] as Map?)?['full_name'] as String?) ?? '',
    facility: ((j['facility'] as Map?)?['name'] as String?) ?? '',
    items: [
      for (final i in (j['items'] as List? ?? const []))
        RxItem.fromJson(i as Map<String, dynamic>),
    ],
    dispensedAt: [
      for (final d in (j['dispenses'] as List? ?? const []))
        ((d as Map)['pharmacy'] as Map)['name'] as String,
    ],
    issuedAt: DateTime.parse(j['issued_at'] as String),
    validUntil: DateTime.parse(j['valid_until'] as String),
  );
  final int id;
  final String code;
  final String status;
  final String doctor;
  final String facility;
  final List<RxItem> items;
  final List<String> dispensedAt;
  final DateTime issuedAt;
  final DateTime validUntil;

  bool get open =>
      (status == 'active' || status == 'partly_dispensed') &&
      validUntil.isAfter(DateTime.now());
}

class PharmacyChoice {
  const PharmacyChoice({
    required this.id,
    required this.name,
    required this.district,
    required this.address,
    required this.phone,
    required this.limited,
    required this.missing,
    required this.have,
  });
  factory PharmacyChoice.fromJson(Map<String, dynamic> j) {
    List<int> ids(String key) => [
      for (final v in (j[key] as List? ?? const [])) v as int,
    ];
    return PharmacyChoice(
      id: j['id'] as int,
      name: j['name'] as String,
      district: (j['district'] as String?) ?? '',
      address: (j['address'] as String?) ?? '',
      phone: (j['phone'] as String?) ?? '',
      limited: ids('limited'),
      missing: ids('missing'),
      have: ids('available').length + ids('limited').length,
    );
  }
  final int id;
  final String name;
  final String district;
  final String address;
  final String phone;
  final List<int> limited;
  final List<int> missing;
  final int have;
}
