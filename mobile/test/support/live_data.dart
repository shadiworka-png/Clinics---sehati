import 'package:sehati_patient/models/booking.dart';

Map<String, dynamic> livePosition({
  String status = 'checked_in',
  int? ahead = 3,
  int? serving = 10,
  String queueStatus = 'open',
}) => {
  'queue_status': queueStatus,
  'status': status,
  'queue_number': 14,
  'serving_number': serving,
  'ahead': ahead,
  'wait_min': ahead == null ? null : ahead * 5,
  'wait_max': ahead == null ? null : ahead * 10,
};

Map<String, dynamic> queueAppointment(String status) => {
  'id': 41,
  'kind': 'queue',
  'status': status,
  'date': isoDate(todayInAden()),
  'slot_start': null,
  'slot_end': null,
  'queue_number': 14,
  'source': 'app',
  'patient': {'id': 3, 'full_name': 'سارة محمد الشميري'},
  'doctor': {'id': 7, 'full_name': 'د. أنور ناجي الأغبري'},
  'facility': {
    'id': 1,
    'name': 'مجمع الأمل الطبي',
    'address': '',
    'landmark': '',
  },
  'service': null,
  'can_cancel': false,
  'created_at': '2026-12-11T09:00:00Z',
  'cancelled_at': null,
};
