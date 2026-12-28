import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:algoverse/features/teacher_onboarding/presentation/pages/become_educator_page.dart';

import 'package:flutter/services.dart';

void main() {
  setUp(() {
    TestWidgetsFlutterBinding.ensureInitialized();
    SharedPreferences.setMockInitialValues({});
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(
      const MethodChannel('plugins.it_nomads.com/flutter_secure_storage'),
      (MethodCall methodCall) async => null,
    );
  });

  testWidgets(
    'BecomeEducatorPage renders Government ID section without overflow on 360x800 screen',
    (WidgetTester tester) async {
      tester.view.physicalSize = const Size(360, 800);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);

      await tester.pumpWidget(
        const MaterialApp(
          home: BecomeEducatorPage(),
        ),
      );

      // Wait for mock profile loading
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 200));

      // Verify Government ID section heading exists
      expect(find.text('Government ID Verification *'), findsOneWidget);

      // Verify privacy notice banner text exists
      expect(
        find.textContaining('MASKED Aadhaar (only last 4 digits visible)'),
        findsOneWidget,
      );

      // Verify document type dropdown label exists
      expect(find.text('Document Type *'), findsOneWidget);

      // Verify Choose File button exists
      expect(find.text('Choose File (JPEG, PNG, PDF)'), findsOneWidget);

      // Verify required consent checkbox text exists
      expect(
        find.textContaining('I consent to AlgoVerse admins viewing this document'),
        findsOneWidget,
      );

      // Verify the submit button is disabled when no document is attached and consent is unticked
      final submitButtonFinder = find.byType(FilledButton);
      expect(submitButtonFinder, findsOneWidget);

      final FilledButton submitButton = tester.widget<FilledButton>(submitButtonFinder);
      expect(submitButton.onPressed, isNull);

      // Tapping consent checkbox toggles state
      final checkboxFinder = find.byType(Checkbox);
      expect(checkboxFinder, findsOneWidget);
      await tester.ensureVisible(checkboxFinder);
      await tester.pumpAndSettle();
      await tester.tap(checkboxFinder);
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 100));

      // Submit button is still disabled because >=1 document must be uploaded
      final FilledButton submitButtonAfterConsent = tester.widget<FilledButton>(submitButtonFinder);
      expect(submitButtonAfterConsent.onPressed, isNull);

      // Verify no RenderFlex overflow error was triggered
      expect(tester.takeException(), isNull);
    },
  );
}
