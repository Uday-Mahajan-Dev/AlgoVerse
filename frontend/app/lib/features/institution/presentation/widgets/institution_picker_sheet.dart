import 'package:flutter/material.dart';
import '../../../../core/network/api_client.dart';
import '../../../../core/storage/token_storage.dart';

class InstitutionPickerSheet extends StatefulWidget {
  final String? currentInstitutionId;
  final String? currentDepartmentId;
  final ValueChanged<Map<String, dynamic>?> onSelected;

  const InstitutionPickerSheet({
    super.key,
    this.currentInstitutionId,
    this.currentDepartmentId,
    required this.onSelected,
  });

  static Future<void> show(
    BuildContext context, {
    String? currentInstitutionId,
    String? currentDepartmentId,
    required ValueChanged<Map<String, dynamic>?> onSelected,
  }) {
    return showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) => InstitutionPickerSheet(
        currentInstitutionId: currentInstitutionId,
        currentDepartmentId: currentDepartmentId,
        onSelected: onSelected,
      ),
    );
  }

  @override
  State<InstitutionPickerSheet> createState() => _InstitutionPickerSheetState();
}

class _InstitutionPickerSheetState extends State<InstitutionPickerSheet> {
  final TextEditingController _searchController = TextEditingController();
  List<dynamic> _institutions = [];
  bool _isLoading = true;
  String? _error;

  Map<String, dynamic>? _selectedInstitution;
  String? _selectedDepartmentId;
  bool _isSaving = false;

  @override
  void initState() {
    super.initState();
    _fetchInstitutions();
  }

  @override
  void dispose() {
    _searchController.dispose();
    super.dispose();
  }

  Future<void> _fetchInstitutions([String? query]) async {
    setState(() {
      _isLoading = true;
      _error = null;
    });

    try {
      final list = await ApiClient.getInstitutions(query: query);
      if (!mounted) return;
      setState(() {
        _institutions = list;
        _isLoading = false;
        if (widget.currentInstitutionId != null && _selectedInstitution == null) {
          try {
            _selectedInstitution = list.firstWhere(
              (i) => i['id'] == widget.currentInstitutionId,
            ) as Map<String, dynamic>;
            _selectedDepartmentId = widget.currentDepartmentId;
          } catch (_) {}
        }
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _error = e.toString().replaceFirst('Exception: ', '');
        _isLoading = false;
      });
    }
  }

  Future<void> _saveSelection() async {
    if (_selectedInstitution == null) return;
    setState(() => _isSaving = true);

    try {
      final token = await TokenStorage.getAccessToken();
      final updated = await ApiClient.setUserInstitution(
        institutionId: _selectedInstitution!['id'].toString(),
        departmentId: _selectedDepartmentId,
        accessToken: token,
      );
      if (!mounted) return;
      widget.onSelected(updated);
      Navigator.of(context).pop();
    } catch (e) {
      if (!mounted) return;
      setState(() => _isSaving = false);
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text('Failed to update institution: ${e.toString().replaceAll('Exception: ', '')}'),
          backgroundColor: Colors.red.shade700,
        ),
      );
    }
  }

  void _openRequestSheet() {
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) => const _RequestInstitutionSheet(),
    );
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final isDark = theme.brightness == Brightness.dark;

    return Container(
      height: MediaQuery.of(context).size.height * 0.85,
      decoration: BoxDecoration(
        color: isDark ? const Color(0xFF1E1E2E) : Colors.white,
        borderRadius: const BorderRadius.vertical(top: Radius.circular(24)),
      ),
      child: SafeArea(
        top: false,
        child: Column(
          children: [
            // Handle bar
            const SizedBox(height: 12),
            Container(
              width: 44,
              height: 4,
              decoration: BoxDecoration(
                color: Colors.grey.shade400,
                borderRadius: BorderRadius.circular(2),
              ),
            ),
            const SizedBox(height: 16),

            // Header
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 20),
              child: Row(
                children: [
                  const Icon(Icons.school_rounded, color: Colors.indigo, size: 26),
                  const SizedBox(width: 10),
                  const Expanded(
                    child: Text(
                      'Select College / Institute',
                      style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
                    ),
                  ),
                  IconButton(
                    icon: const Icon(Icons.close_rounded),
                    onPressed: () => Navigator.of(context).pop(),
                  ),
                ],
              ),
            ),

            // Search Bar
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 8),
              child: TextField(
                controller: _searchController,
                decoration: InputDecoration(
                  hintText: 'Search college, city, or state...',
                  prefixIcon: const Icon(Icons.search_rounded, size: 20),
                  suffixIcon: _searchController.text.isNotEmpty
                      ? IconButton(
                          icon: const Icon(Icons.clear_rounded, size: 18),
                          onPressed: () {
                            _searchController.clear();
                            _fetchInstitutions();
                          },
                        )
                      : null,
                  filled: true,
                  fillColor: isDark ? const Color(0xFF282A36) : Colors.grey.shade100,
                  contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
                  border: OutlineInputBorder(
                    borderRadius: BorderRadius.circular(14),
                    borderSide: BorderSide.none,
                  ),
                ),
                onSubmitted: (val) => _fetchInstitutions(val),
                textInputAction: TextInputAction.search,
              ),
            ),

            // Institution Selected Details (Departments Picker)
            if (_selectedInstitution != null) ...[
              _buildSelectedInstitutionHeader(theme),
            ],

            const Divider(height: 1),

            // List of Institutions
            Expanded(
              child: _isLoading
                  ? const Center(child: CircularProgressIndicator())
                  : _error != null
                      ? Center(
                          child: Column(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              Text(_error!, style: TextStyle(color: Colors.red.shade700)),
                              const SizedBox(height: 8),
                              OutlinedButton(
                                onPressed: () => _fetchInstitutions(_searchController.text),
                                child: const Text('Retry'),
                              ),
                            ],
                          ),
                        )
                      : _institutions.isEmpty
                          ? Center(
                              child: Padding(
                                padding: const EdgeInsets.all(24),
                                child: Column(
                                  mainAxisSize: MainAxisSize.min,
                                  children: [
                                    Icon(Icons.search_off_rounded, size: 48, color: Colors.grey.shade400),
                                    const SizedBox(height: 12),
                                    const Text(
                                      'No verified institutions found',
                                      style: TextStyle(fontWeight: FontWeight.w600, fontSize: 16),
                                    ),
                                    const SizedBox(height: 4),
                                    Text(
                                      'Try a different search or request your college below.',
                                      textAlign: TextAlign.center,
                                      style: TextStyle(color: Colors.grey.shade600, fontSize: 13),
                                    ),
                                  ],
                                ),
                              ),
                            )
                          : ListView.separated(
                              padding: const EdgeInsets.symmetric(vertical: 8),
                              itemCount: _institutions.length,
                              separatorBuilder: (_, index) => const Divider(height: 1, indent: 64),
                              itemBuilder: (ctx, i) {
                                final inst = _institutions[i] as Map<String, dynamic>;
                                final isChosen = _selectedInstitution?['id'] == inst['id'];
                                final univName = inst['university_name']?.toString() ??
                                    inst['university_short_name']?.toString();
                                final location = '${inst['city']}, ${inst['state']}';

                                return ListTile(
                                  leading: CircleAvatar(
                                    backgroundColor: isChosen
                                        ? Colors.indigo
                                        : Colors.indigo.withValues(alpha: 0.1),
                                    child: Icon(
                                      Icons.account_balance_rounded,
                                      color: isChosen ? Colors.white : Colors.indigo,
                                      size: 20,
                                    ),
                                  ),
                                  title: Text(
                                    inst['name']?.toString() ?? '',
                                    style: TextStyle(
                                      fontWeight: isChosen ? FontWeight.bold : FontWeight.w500,
                                      fontSize: 14,
                                    ),
                                  ),
                                  subtitle: Text(
                                    univName != null ? '$location • $univName' : location,
                                    maxLines: 1,
                                    overflow: TextOverflow.ellipsis,
                                    style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
                                  ),
                                  trailing: isChosen
                                      ? const Icon(Icons.check_circle_rounded, color: Colors.indigo)
                                      : null,
                                  onTap: () {
                                    setState(() {
                                      _selectedInstitution = inst;
                                      _selectedDepartmentId = null;
                                    });
                                  },
                                );
                              },
                            ),
            ),

            // Bottom Actions (Request New & Save)
            Container(
              padding: const EdgeInsets.all(16),
              decoration: BoxDecoration(
                color: isDark ? const Color(0xFF1E1E2E) : Colors.white,
                boxShadow: [
                  BoxShadow(
                    color: Colors.black.withValues(alpha: 0.05),
                    offset: const Offset(0, -2),
                    blurRadius: 6,
                  ),
                ],
              ),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  if (_selectedInstitution != null)
                    FilledButton(
                      onPressed: _isSaving ? null : _saveSelection,
                      style: FilledButton.styleFrom(
                        backgroundColor: Colors.indigo,
                        padding: const EdgeInsets.symmetric(vertical: 14),
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                      ),
                      child: _isSaving
                          ? const SizedBox(
                              height: 18,
                              width: 18,
                              child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                            )
                          : const Text(
                              'Save Institution',
                              style: TextStyle(fontWeight: FontWeight.bold, fontSize: 15),
                            ),
                    ),
                  const SizedBox(height: 8),
                  TextButton.icon(
                    onPressed: _openRequestSheet,
                    icon: const Icon(Icons.add_location_alt_outlined, size: 18),
                    label: const Text("Can't find your college? Request it"),
                    style: TextButton.styleFrom(
                      foregroundColor: Colors.indigo,
                      padding: const EdgeInsets.symmetric(vertical: 8),
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildSelectedInstitutionHeader(ThemeData theme) {
    final depts = (_selectedInstitution?['departments'] as List<dynamic>?) ?? [];

    return Container(
      color: Colors.indigo.withValues(alpha: 0.06),
      padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 12),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(
                  'Selected: ${_selectedInstitution?['name']}',
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 13, color: Colors.indigo),
                ),
              ),
              GestureDetector(
                onTap: () {
                  setState(() {
                    _selectedInstitution = null;
                    _selectedDepartmentId = null;
                  });
                },
                child: const Text('Clear', style: TextStyle(fontSize: 12, color: Colors.grey)),
              ),
            ],
          ),
          if (depts.isNotEmpty) ...[
            const SizedBox(height: 8),
            DropdownButtonFormField<String>(
              // ignore: deprecated_member_use
              value: _selectedDepartmentId,
              isExpanded: true,
              decoration: InputDecoration(
                labelText: 'Select Department (Optional)',
                contentPadding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                border: OutlineInputBorder(borderRadius: BorderRadius.circular(10)),
                filled: true,
                fillColor: Colors.white,
              ),
              items: [
                const DropdownMenuItem<String>(
                  value: null,
                  child: Text('None / General', style: TextStyle(fontSize: 13)),
                ),
                ...depts.map((d) {
                  final m = d as Map<String, dynamic>;
                  return DropdownMenuItem<String>(
                    value: m['id'].toString(),
                    child: Text(
                      '${m['name']} (${m['code']})',
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: const TextStyle(fontSize: 13),
                    ),
                  );
                }),
              ],
              onChanged: (val) {
                setState(() => _selectedDepartmentId = val);
              },
            ),
          ],
        ],
      ),
    );
  }
}

class _RequestInstitutionSheet extends StatefulWidget {
  const _RequestInstitutionSheet();

  @override
  State<_RequestInstitutionSheet> createState() => _RequestInstitutionSheetState();
}

class _RequestInstitutionSheetState extends State<_RequestInstitutionSheet> {
  final _formKey = GlobalKey<FormState>();
  final _nameCtrl = TextEditingController();
  final _cityCtrl = TextEditingController();
  final _stateCtrl = TextEditingController();
  final _websiteCtrl = TextEditingController();
  final _emailDomainCtrl = TextEditingController();
  final _univNameCtrl = TextEditingController();

  bool _isSubmitting = false;

  @override
  void dispose() {
    _nameCtrl.dispose();
    _cityCtrl.dispose();
    _stateCtrl.dispose();
    _websiteCtrl.dispose();
    _emailDomainCtrl.dispose();
    _univNameCtrl.dispose();
    super.dispose();
  }

  Future<void> _submitRequest() async {
    if (!_formKey.currentState!.validate()) return;
    setState(() => _isSubmitting = true);

    try {
      final domains = _emailDomainCtrl.text.trim().isNotEmpty
          ? _emailDomainCtrl.text
              .split(',')
              .map((d) => d.trim().replaceAll('@', ''))
              .where((d) => d.isNotEmpty)
              .toList()
          : <String>[];

      await ApiClient.requestInstitution(
        name: _nameCtrl.text.trim(),
        city: _cityCtrl.text.trim(),
        state: _stateCtrl.text.trim(),
        website: _websiteCtrl.text.trim().isNotEmpty ? _websiteCtrl.text.trim() : null,
        emailDomains: domains.isNotEmpty ? domains : null,
        universityName: _univNameCtrl.text.trim().isNotEmpty ? _univNameCtrl.text.trim() : null,
      );

      if (!mounted) return;
      Navigator.of(context).pop();
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Requested! An admin will review and verify your college.'),
          backgroundColor: Colors.green,
        ),
      );
    } catch (e) {
      if (!mounted) return;
      setState(() => _isSubmitting = false);
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text('Failed to submit: ${e.toString().replaceAll('Exception: ', '')}'),
          backgroundColor: Colors.red.shade700,
        ),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final isDark = theme.brightness == Brightness.dark;

    return Container(
      height: MediaQuery.of(context).size.height * 0.85,
      padding: EdgeInsets.only(
        bottom: MediaQuery.of(context).viewInsets.bottom,
      ),
      decoration: BoxDecoration(
        color: isDark ? const Color(0xFF1E1E2E) : Colors.white,
        borderRadius: const BorderRadius.vertical(top: Radius.circular(24)),
      ),
      child: SafeArea(
        top: false,
        child: Column(
          children: [
            const SizedBox(height: 12),
            Container(
              width: 44,
              height: 4,
              decoration: BoxDecoration(
                color: Colors.grey.shade400,
                borderRadius: BorderRadius.circular(2),
              ),
            ),
            const SizedBox(height: 16),
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 20),
              child: Row(
                children: [
                  const Icon(Icons.add_business_rounded, color: Colors.indigo, size: 24),
                  const SizedBox(width: 10),
                  const Expanded(
                    child: Text(
                      'Request Your College',
                      style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
                    ),
                  ),
                  IconButton(
                    icon: const Icon(Icons.close_rounded),
                    onPressed: () => Navigator.of(context).pop(),
                  ),
                ],
              ),
            ),
            const Divider(height: 1),
            Expanded(
              child: SingleChildScrollView(
                padding: const EdgeInsets.all(20),
                child: Form(
                  key: _formKey,
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Text(
                        "Can't find your college in the list? Submit its details and our admin team will review and verify it for your campus community.",
                        style: TextStyle(fontSize: 13, color: Colors.grey.shade600),
                      ),
                      const SizedBox(height: 18),
                      TextFormField(
                        controller: _nameCtrl,
                        decoration: const InputDecoration(
                          labelText: 'College / Institute Name *',
                          hintText: 'e.g. Vidyalankar Institute of Technology',
                          border: OutlineInputBorder(),
                        ),
                        validator: (v) => v == null || v.trim().isEmpty ? 'Name is required' : null,
                      ),
                      const SizedBox(height: 14),
                      Row(
                        children: [
                          Expanded(
                            child: TextFormField(
                              controller: _cityCtrl,
                              decoration: const InputDecoration(
                                labelText: 'City *',
                                hintText: 'Mumbai',
                                border: OutlineInputBorder(),
                              ),
                              validator: (v) => v == null || v.trim().isEmpty ? 'Required' : null,
                            ),
                          ),
                          const SizedBox(width: 12),
                          Expanded(
                            child: TextFormField(
                              controller: _stateCtrl,
                              decoration: const InputDecoration(
                                labelText: 'State *',
                                hintText: 'Maharashtra',
                                border: OutlineInputBorder(),
                              ),
                              validator: (v) => v == null || v.trim().isEmpty ? 'Required' : null,
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 14),
                      TextFormField(
                        controller: _univNameCtrl,
                        decoration: const InputDecoration(
                          labelText: 'Affiliated University (Optional)',
                          hintText: 'e.g. University of Mumbai',
                          border: OutlineInputBorder(),
                        ),
                      ),
                      const SizedBox(height: 14),
                      TextFormField(
                        controller: _emailDomainCtrl,
                        decoration: const InputDecoration(
                          labelText: 'Official Email Domain (Optional)',
                          hintText: 'e.g. vit.edu.in',
                          helperText: 'For automatic verification of student/faculty accounts',
                          border: OutlineInputBorder(),
                        ),
                      ),
                      const SizedBox(height: 14),
                      TextFormField(
                        controller: _websiteCtrl,
                        decoration: const InputDecoration(
                          labelText: 'Official Website (Optional)',
                          hintText: 'https://vit.edu.in',
                          border: OutlineInputBorder(),
                        ),
                      ),
                      const SizedBox(height: 24),
                      FilledButton(
                        onPressed: _isSubmitting ? null : _submitRequest,
                        style: FilledButton.styleFrom(
                          backgroundColor: Colors.indigo,
                          padding: const EdgeInsets.symmetric(vertical: 14),
                          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                        ),
                        child: _isSubmitting
                            ? const SizedBox(
                                height: 18,
                                width: 18,
                                child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                              )
                            : const Text(
                                'Submit Request',
                                style: TextStyle(fontWeight: FontWeight.bold, fontSize: 15),
                              ),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
