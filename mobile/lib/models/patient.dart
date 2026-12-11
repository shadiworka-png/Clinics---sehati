import 'booking.dart';

/// A patient record: the account holder's own, or a family member's.
class Patient {
  const Patient({
    required this.id,
    required this.fullName,
    required this.dateOfBirth,
    required this.sex,
    this.relationship = '',
  });

  factory Patient.fromJson(Map<String, dynamic> json) => Patient(
    id: json['id'] as int,
    fullName: json['full_name'] as String,
    dateOfBirth: DateTime.parse(json['date_of_birth'] as String),
    sex: json['sex'] as String,
    relationship: (json['relationship'] as String?) ?? '',
  );

  final int id;
  final String fullName;
  final DateTime dateOfBirth;

  /// `male` or `female`.
  final String sex;
  final String relationship;

  /// Whole years on [today] (Aden time by default).
  int ageOn([DateTime? today]) {
    final now = today ?? nowInAden();
    var years = now.year - dateOfBirth.year;
    if (now.month < dateOfBirth.month ||
        (now.month == dateOfBirth.month && now.day < dateOfBirth.day)) {
      years--;
    }
    return years < 0 ? 0 : years;
  }
}

/// What the form sends; the server fills in the rest.
class PatientInput {
  const PatientInput({
    required this.fullName,
    required this.dateOfBirth,
    required this.sex,
    this.relationship,
  });

  final String fullName;
  final DateTime dateOfBirth;
  final String sex;

  /// Only for family members (the server ignores it on the own profile).
  final String? relationship;

  Map<String, dynamic> toJson() => {
    'full_name': fullName.trim(),
    'date_of_birth': isoDate(dateOfBirth),
    'sex': sex,
    if (relationship != null) 'relationship': relationship!.trim(),
  };
}
