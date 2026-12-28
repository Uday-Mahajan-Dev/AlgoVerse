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
    'Admin dashboard Overview, Faculty, and Profile render at 360x800 without RenderFlex overflow',
    (WidgetTester tester) async {
      tester.view.physicalSize = const Size(360, 800);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);

      final dummyEducator = {
        'id': 'faculty-1',
        'name': 'Dr. Robert Oppenheimer With A Very Long Faculty Name',
        'email': 'robert.oppenheimer.long.email@example.com',
        'role': 'PROFESSOR',
        'status': 'VERIFIED',
        'is_verified': true,
        'institution': 'Princeton Institute for Advanced Study',
        'designation': 'Senior Professor of Theoretical Physics',
        'subject_expertise': 'Quantum Mechanics & Algorithms',
        'bio': 'Passionate researcher and mentor.',
        'date_of_birth': '1990-04-22',
        'age': 36,
        'class_code': 'PHY999',
        'is_class_active': true,
        'capacity': 30,
        'approved_mentees_count': 12,
        'published_problems_count': 8,
        'published_quizzes_count': 4,
        'average_rating': 4.9,
        'documents': [
          {
            'id': 'doc-1',
            'document_type': 'COLLEGE_ID',
            'original_filename': 'princeton_faculty_card.jpg',
            'size_bytes': 204800,
            'is_deleted': false,
          },
          {
            'id': 'doc-2',
            'document_type': 'AADHAAR_MASKED',
            'original_filename': 'aadhaar_doc.pdf',
            'size_bytes': 102400,
            'is_deleted': true,
          }
        ],
        'application_history': [
          {
            'status': 'APPROVED',
            'requested_role': 'PROFESSOR',
            'created_at': '2026-09-01T10:00:00Z',
            'admin_note': 'Approved after credential verification.',
          }
        ],
      };

      final mockClient = MockClient((request) async {
        final path = request.url.path;

        if (path.contains('admin/overview')) {
          return http.Response(
            jsonEncode({
              'total_users': 150,
              'students': 120,
              'verified_educators': 10,
              'pending_applications': 4,
              'revoked_or_removed_educators': 2,
              'active_users_this_week': 45,
              'submissions_today': 20,
              'quizzes_taken_this_week': 15,
              'new_signups_this_week': 9,
            }),
            200,
            headers: {'content-type': 'application/json'},
          );
        }

        if (path.contains('admin/educators/faculty-1')) {
          return http.Response(
            jsonEncode(dummyEducator),
            200,
            headers: {'content-type': 'application/json'},
          );
        }

        if (path.contains('admin/educators')) {
          return http.Response(
            jsonEncode({
              'items': [dummyEducator],
              'total': 1,
              'page': 1,
              'page_size': 20,
              'total_pages': 1,
            }),
            200,
            headers: {'content-type': 'application/json'},
          );
        }

        if (path.contains('admin/audit-log')) {
          return http.Response(
            jsonEncode({
              'items': [
                {
                  'id': 'log-1',
                  'admin_id': 'admin-1',
                  'action': 'REMOVE_FACULTY',
                  'target_type': 'FACULTY',
                  'target_id': 'fac-old',
                  'details': {
                    'faculty_name': 'Prof. Old Member',
                    'reason': 'Inactive account and requested removal',
                  },
                  'created_at': '2026-11-04T12:00:00Z',
                },
                {
                  'id': 'log-2',
                  'admin_id': 'admin-1',
                  'action': 'APPROVE_APPLICATION',
                  'target_type': 'APPLICATION',
                  'target_id': 'app-1',
                  'details': {
                    'applicant_name': 'Dr. Alan Turing',
                  },
                  'created_at': '2026-11-04T11:00:00Z',
                },
              ],
              'total': 2,
              'page': 1,
              'page_size': 20,
              'total_pages': 1,
            }),
            200,
            headers: {'content-type': 'application/json'},
          );
        }

        if (path.contains('admin/me')) {
          return http.Response(
            jsonEncode({
              'id': 'admin-1',
              'name': 'Master Admin',
              'email': 'admin@algoverse.dev',
              'role': 'ADMIN',
              'created_at': '2026-01-01T00:00:00Z',
              'actions_this_month': 28,
            }),
            200,
            headers: {'content-type': 'application/json'},
          );
        }

        return http.Response('{"items": []}', 200, headers: {'content-type': 'application/json'});
      });

      // Hook into FlutterError to capture exact overflow information
      String? overflowDetail;
      final originalOnError = FlutterError.onError;
      FlutterError.onError = (FlutterErrorDetails details) {
        if (details.exceptionAsString().contains('overflowed')) {
          overflowDetail = details.toString();
        }
        originalOnError?.call(details);
      };
      addTearDown(() => FlutterError.onError = originalOnError);

      await http.runWithClient(
        () async {
          // 1. Pump Overview Tab (index 0)
          await tester.pumpWidget(
            const ProviderScope(
              child: MaterialApp(
                home: AdminEducatorsPage(initialTabIndex: 0),
              ),
            ),
          );

          await tester.pump();
          await tester.pumpAndSettle();

          // Verify Overview KPIs render
          expect(find.text('Pending Applications'), findsOneWidget);
          expect(find.text('Verified Educators'), findsOneWidget);
          expect(find.text('Total Students'), findsOneWidget);
          expect(find.text('Submissions Today'), findsOneWidget);
          expect(find.text('Recent Admin Activity'), findsOneWidget);
          expect(overflowDetail, isNull);

          // 2. Switch to Faculty Tab (index 2)
          await tester.tap(find.text('Faculty'));
          await tester.pumpAndSettle();

          // Verify Faculty card rendered with name and badges
          expect(find.textContaining('Dr. Robert Oppenheimer'), findsOneWidget);
          expect(find.text('VERIFIED'), findsOneWidget);
          expect(find.text('12 Mentees'), findsOneWidget);
          expect(overflowDetail, isNull);

          // Tap card to open Faculty Detail Page
          await tester.tap(find.textContaining('Dr. Robert Oppenheimer'));
          await tester.pumpAndSettle();

          // Verify Faculty Detail elements
          expect(find.text('Classroom Details'), findsOneWidget);
          expect(find.text('PHY999'), findsOneWidget);
          expect(find.text('Verification Documents'), findsOneWidget);
          expect(find.text('Deleted after review (30-day retention)'), findsOneWidget);
          expect(overflowDetail, isNull);

          // Scroll to Remove from Faculty button
          await tester.scrollUntilVisible(
            find.text('Remove from Faculty'),
            100.0,
            scrollable: find.byType(Scrollable).last,
          );
          await tester.pumpAndSettle();
          expect(find.text('Remove from Faculty'), findsOneWidget);

          if (overflowDetail != null) {
            // ignore: avoid_print
            print('CAPTURED OVERFLOW DETAIL:\n$overflowDetail');
          }
          expect(overflowDetail, isNull);

          // Tap Remove from Faculty button
          await tester.tap(find.text('Remove from Faculty'));
          await tester.pumpAndSettle();

          // Verify Remove confirmation dialog rendered without overflow
          expect(find.text('Remove Faculty Member'), findsOneWidget);
          expect(find.textContaining('This action will execute the following:'), findsOneWidget);
          expect(find.text('Type REMOVE to confirm:'), findsOneWidget);
          expect(overflowDetail, isNull);

          // Dismiss dialog
          await tester.tap(find.text('Cancel'));
          await tester.pumpAndSettle();

          // Pop Faculty Detail Page back to Admin tab
          final NavigatorState navigator = tester.state(find.byType(Navigator).last);
          navigator.pop();
          await tester.pumpAndSettle();

          // 3. Switch to Profile Tab (index 3)
          await tester.tap(find.text('Profile'));
          await tester.pumpAndSettle();

          // Verify Profile & Audit log rendered
          expect(find.text('Master Admin'), findsOneWidget);
          expect(find.text('admin@algoverse.dev'), findsOneWidget);
          expect(find.text('Admin Audit Log'), findsOneWidget);
          expect(find.textContaining('You removed faculty Prof. Old Member'), findsOneWidget);
          expect(find.text('Logout of Admin Panel'), findsOneWidget);
          expect(overflowDetail, isNull);
        },
        () => mockClient,
      );
    },
  );
}
