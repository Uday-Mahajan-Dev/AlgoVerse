import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:algoverse/core/storage/token_storage.dart';
import 'package:algoverse/features/admin/presentation/pages/admin_educators_page.dart';

void main() {
  setUp(() async {
    TestWidgetsFlutterBinding.ensureInitialized();
    SharedPreferences.setMockInitialValues({});
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(
      const MethodChannel('plugins.it_nomads.com/flutter_secure_storage'),
      (MethodCall methodCall) async => null,
    );
    await TokenStorage.saveTokens(
      accessToken: 'test-admin-token',
      refreshToken: 'test-admin-refresh',
      role: 'ADMIN',
    );
  });

  testWidgets(
    'AdminEducatorsPage renders 3 applications on 360x800 screen without RenderFlex overflow',
    (WidgetTester tester) async {
      tester.view.physicalSize = const Size(360, 800);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);

      final dummyApplications = [
        {
          'id': 'app-1',
          'applicant_name': 'Dr. Alexander Montgomery Vance With Long Name',
          'applicant_email': 'alexander.montgomery.long.email@example.com',
          'requested_role': 'PROFESSOR',
          'age_at_application': 26,
          'date_of_birth_at_application': '2000-10-01',
          'institution_name': 'Vellore Institute of Technology',
          'designation': 'Professor',
          'subject_expertise': 'DSA & Advanced Algorithms',
          'bio': 'Passionate professor with extensive background in algorithms.',
          'created_at': '2026-10-24T10:15:30Z',
          'documents': [
            {
              'id': 'doc-1',
              'document_type': 'COLLEGE_ID',
              'original_filename': 'faculty_id_card.pdf',
              'size_bytes': 1048576,
              'is_deleted': false,
            }
          ],
        },
        {
          'id': 'app-2',
          'applicant_name': 'Dr. Beatrice Longname-Wellington',
          'applicant_email': 'beatrice.longname@example.com',
          'requested_role': 'ASSISTANT',
          'age_at_application': 28,
          'date_of_birth_at_application': '1998-05-15',
          'institution_name': 'Massachusetts Institute of Technology',
          'designation': 'Assistant Professor',
          'subject_expertise': 'System Design & OS',
          'bio': 'Systems researcher and competitive programmer.',
          'created_at': '2026-10-24T11:00:00Z',
          'documents': [],
        },
        {
          'id': 'app-3',
          'applicant_name': 'Prof. Christopher Vance Columbus III',
          'applicant_email': 'christopher.columbus.vance@example.com',
          'requested_role': 'PROFESSOR',
          'age_at_application': 35,
          'date_of_birth_at_application': '1991-03-22',
          'institution_name': 'Indian Institute of Technology Bombay',
          'designation': 'Professor',
          'subject_expertise': 'Database Internals & Graph Theory',
          'bio': 'Database researcher and educator.',
          'created_at': '2026-10-24T11:30:00Z',
          'documents': [],
        },
      ];

      final mockClient = MockClient((request) async {
        if (request.url.path.contains('admin/overview')) {
          return http.Response(
            jsonEncode({
              'pending_applications': 3,
              'verified_educators': 5,
              'students': 100,
              'active_users_this_week': 25,
              'submissions_today': 12,
              'new_signups_this_week': 8,
            }),
            200,
            headers: {'content-type': 'application/json'},
          );
        }
        if (request.url.path.contains('admin/educator-applications')) {
          return http.Response(
            jsonEncode({'items': dummyApplications, 'total': 3, 'page': 1, 'page_size': 20, 'total_pages': 1}),
            200,
            headers: {'content-type': 'application/json'},
          );
        }
        if (request.url.path.contains('admin/pending-educators') || request.url.path.contains('admin/educators')) {
          return http.Response(
            jsonEncode({'items': [], 'total': 0, 'page': 1, 'page_size': 20, 'total_pages': 1}),
            200,
            headers: {'content-type': 'application/json'},
          );
        }
        return http.Response('{"items": []}', 200, headers: {'content-type': 'application/json'});
      });

      await http.runWithClient(
        () async {
          await tester.pumpWidget(
            const ProviderScope(
              child: MaterialApp(
                home: AdminEducatorsPage(initialTabIndex: 1),
              ),
            ),
          );

          await tester.pump();
          await tester.pumpAndSettle();

          // Verify first two applications are visible immediately
          expect(find.textContaining('Dr. Alexander Montgomery'), findsOneWidget);
          expect(find.textContaining('Dr. Beatrice Longname'), findsOneWidget);

          // Verify age and applied dates are rendered
          expect(find.text('Age: 26 yrs (2000-10-01)'), findsOneWidget);

          // Drag up to reveal the third application
          await tester.drag(find.byType(ListView), const Offset(0, -600));
          await tester.pumpAndSettle();

          // Verify third application is rendered
          expect(find.textContaining('Prof. Christopher Vance'), findsOneWidget);

          // Verify NO RenderFlex overflow exception occurred throughout layout and scrolling
          expect(tester.takeException(), isNull);
        },
        () => mockClient,
      );
    },
  );
}
