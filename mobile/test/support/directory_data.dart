const facility = {
  'id': 1,
  'kind': 'clinic',
  'name': 'مجمع الأمل الطبي',
  'district': 2,
  'district_name': 'القاهرة',
  'address': 'شارع جمال',
  'landmark': 'بجوار البريد',
};

Map<String, dynamic> doctorCard(int id, String name) => {
  'id': id,
  'full_name': name,
  'specialties': [
    {'id': 5, 'name': 'طب الأطفال'},
  ],
  'facility': facility,
  'working_hours': [
    for (var day = 0; day < 7; day++)
      {'weekday': day, 'start_time': '08:00:00', 'end_time': '13:00:00'},
  ],
};

Map<String, dynamic> page(
  List<Map<String, dynamic>> rows, {
  int? count,
  String? next,
}) => {
  'count': count ?? rows.length,
  'next': next,
  'previous': null,
  'results': rows,
};

final doctorProfile = {
  ...doctorCard(7, 'د. منى أحمد العبسي'),
  'bio': 'خبرة 10 سنوات',
  'services': [
    {'id': 1, 'name': 'كشف عام', 'price_yer': 3000, 'duration_minutes': 15},
  ],
  'facility_phone': '04210000',
  'today': {
    'date': '2026-12-11',
    'works_today': true,
    'remote_queue': true,
    'queue_id': 1,
    'queue_status': 'open',
    'waiting': 4,
    'serving_number': 12,
  },
};

const specialties = [
  {'id': 5, 'name': 'طب الأطفال'},
  {'id': 6, 'name': 'الباطنية'},
];

const districts = [
  {'id': 2, 'name': 'القاهرة', 'governorate': 'تعز'},
];
