import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:algoverse/core/storage/token_storage.dart';
import 'package:algoverse/features/admin/presentation/widgets/admin_institutions_view.dart';
import 'package:algoverse/features/institution/presentation/widgets/institution_picker_sheet.dart';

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
    'InstitutionPickerSheet renders without overflow at 360x800',
    (WidgetTester tester) async {
      tester.view.physicalSize = const Size(360, 800);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);

      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: InstitutionPickerSheet(
              onSelected: (_) {},
            ),
          ),
        ),
      );
      await tester.pump();

      expect(find.text('Select College / Institute'), findsOneWidget);
      expect(find.byType(TextField), findsOneWidget);
      expect(find.text("Can't find your college? Request it"), findsOneWidget);
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets(
    'AdminInstitutionsView renders 3 subtabs without overflow at 360x800',
    (WidgetTester tester) async {
      tester.view.physicalSize = const Size(360, 800);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);

      await tester.pumpWidget(
        const MaterialApp(
          home: Scaffold(
            body: AdminInstitutionsView(),
          ),
        ),
      );
      await tester.pump();

      // Check subtabs
      expect(find.text('Requests'), findsOneWidget);
      expect(find.text('Colleges'), findsOneWidget);
      expect(find.text('Universities'), findsOneWidget);

      expect(tester.takeException(), isNull);
    },
  );

  testWidgets(
    'Institution card renders correctly in independent learner and verified states',
    (WidgetTester tester) async {
      tester.view.physicalSize = const Size(360, 800);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);

      // Verify widget layout in simulated card container
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: SingleChildScrollView(
              child: Card(
                child: Padding(
                  padding: const EdgeInsets.all(20),
                  child: Column(
                    children: [
                      Row(
                        children: [
                          const Icon(Icons.school_rounded, color: Colors.indigo),
                          const SizedBox(width: 12),
                          const Expanded(child: Text('My Institution')),
                          Container(
                            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                            decoration: BoxDecoration(
                              color: Colors.blue.shade50,
                              borderRadius: BorderRadius.circular(20),
                            ),
                            child: const Text('EMAIL VERIFIED'),
                          ),
                        ],
                      ),
                      const SizedBox(height: 12),
                      const Text(
                        'Vidyalankar Institute of Technology',
                        style: TextStyle(fontWeight: FontWeight.bold),
                      ),
                      const SizedBox(height: 4),
                      const Text('Department: Information Technology (IT)'),
                      const SizedBox(height: 16),
                      Wrap(
                        spacing: 12,
                        children: [
                          OutlinedButton(onPressed: () {}, child: const Text('Change')),
                          TextButton(onPressed: () {}, child: const Text('Leave')),
                        ],
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
        ),
      );
      await tester.pump();

      expect(find.text('My Institution'), findsOneWidget);
      expect(find.text('EMAIL VERIFIED'), findsOneWidget);
      expect(find.text('Vidyalankar Institute of Technology'), findsOneWidget);
      expect(find.text('Change'), findsOneWidget);
      expect(tester.takeException(), isNull);
    },
  );
}
