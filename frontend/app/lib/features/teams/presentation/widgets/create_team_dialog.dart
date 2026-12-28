import 'package:flutter/material.dart';
import '../../../../core/network/api_client.dart';
import '../../../../core/storage/token_storage.dart';

class CreateTeamDialog extends StatefulWidget {
  final int activeTeamsCount;
  final VoidCallback onCreated;

  const CreateTeamDialog({
    super.key,
    required this.activeTeamsCount,
    required this.onCreated,
  });

  static Future<void> show(
    BuildContext context, {
    required int activeTeamsCount,
    required VoidCallback onCreated,
  }) {
    return showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) => CreateTeamDialog(
        activeTeamsCount: activeTeamsCount,
        onCreated: onCreated,
      ),
    );
  }

  @override
  State<CreateTeamDialog> createState() => _CreateTeamDialogState();
}

class _CreateTeamDialogState extends State<CreateTeamDialog> {
  final _formKey = GlobalKey<FormState>();
  final _nameController = TextEditingController();
  final _descController = TextEditingController();
  final _subjectController = TextEditingController();
  final _capacityController = TextEditingController(text: '100');

  String _visibility = 'PRIVATE'; // 'PUBLIC' or 'PRIVATE'
  bool _isSubmitting = false;
  String? _errorMessage;

  @override
  void dispose() {
    _nameController.dispose();
    _descController.dispose();
    _subjectController.dispose();
    _capacityController.dispose();
    super.dispose();
  }

  bool get _isLimitReached => widget.activeTeamsCount >= 10;

  bool get _isFormValid {
    if (_isLimitReached) return false;
    final name = _nameController.text.trim();
    if (name.length < 3 || name.length > 60) return false;
    if (_visibility == 'PRIVATE') {
      final cap = int.tryParse(_capacityController.text.trim());
      if (cap == null || cap < 10 || cap > 500) return false;
    }
    return true;
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate() || !_isFormValid || _isSubmitting) {
      return;
    }

    setState(() {
      _isSubmitting = true;
      _errorMessage = null;
    });

    try {
      final token = await TokenStorage.getAccessToken();
      if (token == null || token.isEmpty) {
        throw Exception('Authentication required');
      }

      int? capacity;
      if (_visibility == 'PRIVATE') {
        capacity = int.tryParse(_capacityController.text.trim()) ?? 100;
      }

      await ApiClient.createTeam(
        name: _nameController.text.trim(),
        description: _descController.text.trim(),
        subject: _subjectController.text.trim(),
        visibility: _visibility,
        capacity: capacity,
        accessToken: token,
      );

      if (mounted) {
        widget.onCreated();
        Navigator.of(context).pop();
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('Team created successfully!'),
            backgroundColor: Colors.green,
          ),
        );
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _errorMessage = e.toString().replaceAll('Exception: ', '');
          _isSubmitting = false;
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final bottomInset = MediaQuery.of(context).viewInsets.bottom;

    return Container(
      decoration: const BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      padding: EdgeInsets.fromLTRB(20, 16, 20, 20 + bottomInset),
      constraints: BoxConstraints(
        maxHeight: MediaQuery.of(context).size.height * 0.9,
      ),
      child: SingleChildScrollView(
        child: Form(
          key: _formKey,
          onChanged: () => setState(() {}),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Center(
                child: Container(
                  width: 40,
                  height: 4,
                  decoration: BoxDecoration(
                    color: Colors.grey.shade300,
                    borderRadius: BorderRadius.circular(2),
                  ),
                ),
              ),
              const SizedBox(height: 16),
              Row(
                children: [
                  Container(
                    padding: const EdgeInsets.all(8),
                    decoration: BoxDecoration(
                      color: Colors.purple.shade100,
                      borderRadius: BorderRadius.circular(10),
                    ),
                    child: const Icon(
                      Icons.groups_rounded,
                      color: Colors.purple,
                      size: 22,
                    ),
                  ),
                  const SizedBox(width: 12),
                  const Expanded(
                    child: Text(
                      'Create New Team',
                      style: TextStyle(
                        fontSize: 18,
                        fontWeight: FontWeight.bold,
                        color: Color(0xFF0F172A),
                      ),
                    ),
                  ),
                  IconButton(
                    onPressed: () => Navigator.of(context).pop(),
                    icon: const Icon(Icons.close_rounded),
                    visualDensity: VisualDensity.compact,
                  ),
                ],
              ),
              if (_isLimitReached) ...[
                const SizedBox(height: 12),
                Container(
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: Colors.amber.shade50,
                    borderRadius: BorderRadius.circular(10),
                    border: Border.all(color: Colors.amber.shade300),
                  ),
                  child: Row(
                    children: [
                      Icon(Icons.warning_amber_rounded,
                          color: Colors.amber.shade900, size: 20),
                      const SizedBox(width: 8),
                      const Expanded(
                        child: Text(
                          'You have reached the maximum limit of 10 active teams.',
                          style: TextStyle(
                            fontSize: 12,
                            fontWeight: FontWeight.w600,
                            color: Color(0xFF78350F),
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              ],
              if (_errorMessage != null) ...[
                const SizedBox(height: 12),
                Container(
                  padding: const EdgeInsets.all(10),
                  decoration: BoxDecoration(
                    color: Colors.red.shade50,
                    borderRadius: BorderRadius.circular(8),
                    border: Border.all(color: Colors.red.shade200),
                  ),
                  child: Text(
                    _errorMessage!,
                    style: TextStyle(fontSize: 12, color: Colors.red.shade800),
                  ),
                ),
              ],
              const SizedBox(height: 16),
              // Team Name
              TextFormField(
                controller: _nameController,
                decoration: InputDecoration(
                  labelText: 'Team Name *',
                  hintText: 'e.g. CS201 - Data Structures Lab',
                  border: OutlineInputBorder(
                    borderRadius: BorderRadius.circular(12),
                  ),
                  prefixIcon: const Icon(Icons.badge_outlined, size: 20),
                ),
                validator: (val) {
                  final text = val?.trim() ?? '';
                  if (text.length < 3 || text.length > 60) {
                    return 'Team name must be between 3 and 60 characters';
                  }
                  return null;
                },
              ),
              const SizedBox(height: 14),
              // Subject
              TextFormField(
                controller: _subjectController,
                decoration: InputDecoration(
                  labelText: 'Subject / Topic (Optional)',
                  hintText: 'e.g. Algorithms & Data Structures',
                  border: OutlineInputBorder(
                    borderRadius: BorderRadius.circular(12),
                  ),
                  prefixIcon: const Icon(Icons.menu_book_outlined, size: 20),
                ),
              ),
              const SizedBox(height: 14),
              // Description
              TextFormField(
                controller: _descController,
                maxLines: 2,
                maxLength: 300,
                decoration: InputDecoration(
                  labelText: 'Description (Optional)',
                  hintText: 'Brief summary of this team’s goals and syllabus...',
                  border: OutlineInputBorder(
                    borderRadius: BorderRadius.circular(12),
                  ),
                ),
              ),
              const SizedBox(height: 8),
              // Visibility Toggle
              const Text(
                'Team Visibility',
                style: TextStyle(
                  fontSize: 13,
                  fontWeight: FontWeight.w600,
                  color: Color(0xFF0F172A),
                ),
              ),
              const SizedBox(height: 6),
              Row(
                children: [
                  Expanded(
                    child: OutlinedButton(
                      onPressed: () {
                        setState(() => _visibility = 'PUBLIC');
                      },
                      style: OutlinedButton.styleFrom(
                        backgroundColor: _visibility == 'PUBLIC'
                            ? Colors.teal.shade50
                            : Colors.white,
                        side: BorderSide(
                          color: _visibility == 'PUBLIC'
                              ? Colors.teal
                              : Colors.grey.shade300,
                          width: _visibility == 'PUBLIC' ? 2 : 1,
                        ),
                        padding: const EdgeInsets.symmetric(vertical: 12),
                        shape: RoundedRectangleBorder(
                          borderRadius: BorderRadius.circular(10),
                        ),
                      ),
                      child: Column(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Icon(
                            Icons.public,
                            color: _visibility == 'PUBLIC'
                                ? Colors.teal.shade800
                                : Colors.grey.shade700,
                            size: 20,
                          ),
                          const SizedBox(height: 4),
                          Text(
                            'PUBLIC',
                            style: TextStyle(
                              fontSize: 12,
                              fontWeight: FontWeight.bold,
                              color: _visibility == 'PUBLIC'
                                  ? Colors.teal.shade900
                                  : Colors.grey.shade700,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: OutlinedButton(
                      onPressed: () {
                        setState(() => _visibility = 'PRIVATE');
                      },
                      style: OutlinedButton.styleFrom(
                        backgroundColor: _visibility == 'PRIVATE'
                            ? Colors.purple.shade50
                            : Colors.white,
                        side: BorderSide(
                          color: _visibility == 'PRIVATE'
                              ? Colors.purple
                              : Colors.grey.shade300,
                          width: _visibility == 'PRIVATE' ? 2 : 1,
                        ),
                        padding: const EdgeInsets.symmetric(vertical: 12),
                        shape: RoundedRectangleBorder(
                          borderRadius: BorderRadius.circular(10),
                        ),
                      ),
                      child: Column(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Icon(
                            Icons.lock_outline_rounded,
                            color: _visibility == 'PRIVATE'
                                ? Colors.purple.shade800
                                : Colors.grey.shade700,
                            size: 20,
                          ),
                          const SizedBox(height: 4),
                          Text(
                            'PRIVATE',
                            style: TextStyle(
                              fontSize: 12,
                              fontWeight: FontWeight.bold,
                              color: _visibility == 'PRIVATE'
                                  ? Colors.purple.shade900
                                  : Colors.grey.shade700,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 10),
              // Helper note
              Container(
                padding: const EdgeInsets.all(10),
                decoration: BoxDecoration(
                  color: Colors.grey.shade50,
                  borderRadius: BorderRadius.circular(10),
                  border: Border.all(color: Colors.grey.shade200),
                ),
                child: Text(
                  _visibility == 'PUBLIC'
                      ? 'Public teams let any student join instantly to receive announcements. No join requests or mentee links are created.'
                      : 'Private teams require a unique class code and your approval. Approved members become classroom mentees.',
                  style: TextStyle(
                    fontSize: 11,
                    color: Colors.grey.shade700,
                    height: 1.3,
                  ),
                ),
              ),
              if (_visibility == 'PRIVATE') ...[
                const SizedBox(height: 14),
                TextFormField(
                  controller: _capacityController,
                  keyboardType: TextInputType.number,
                  decoration: InputDecoration(
                    labelText: 'Capacity (10 – 500 students)',
                    hintText: '100',
                    border: OutlineInputBorder(
                      borderRadius: BorderRadius.circular(12),
                    ),
                    prefixIcon:
                        const Icon(Icons.people_alt_outlined, size: 20),
                  ),
                  validator: (val) {
                    final num = int.tryParse(val?.trim() ?? '');
                    if (num == null || num < 10 || num > 500) {
                      return 'Capacity must be between 10 and 500';
                    }
                    return null;
                  },
                ),
              ],
              const SizedBox(height: 20),
              FilledButton(
                onPressed:
                    (!_isFormValid || _isSubmitting) ? null : _submit,
                style: FilledButton.styleFrom(
                  backgroundColor: Colors.purple.shade700,
                  padding: const EdgeInsets.symmetric(vertical: 14),
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(12),
                  ),
                ),
                child: _isSubmitting
                    ? const SizedBox(
                        height: 20,
                        width: 20,
                        child: CircularProgressIndicator(
                          strokeWidth: 2,
                          color: Colors.white,
                        ),
                      )
                    : const Text(
                        'Create Team',
                        style: TextStyle(
                          fontSize: 15,
                          fontWeight: FontWeight.bold,
                        ),
                      ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

