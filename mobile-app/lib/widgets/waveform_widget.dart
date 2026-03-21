import 'dart:math' as math;

import 'package:flutter/material.dart';

/// Animated bar waveform driven by an audio level value in [0, 1].
///
/// [active] — whether audio is currently flowing (used for color).
/// [level]  — normalised amplitude in [0, 1].
/// [label]  — label shown below the waveform.
/// [color]  — bar color when active.
class WaveformWidget extends StatefulWidget {
  final double level;
  final bool active;
  final String label;
  final Color color;
  final int barCount;

  const WaveformWidget({
    super.key,
    required this.level,
    required this.active,
    required this.label,
    this.color = const Color(0xFF7C3AED), // violet-700
    this.barCount = 9,
  });

  @override
  State<WaveformWidget> createState() => _WaveformWidgetState();
}

class _WaveformWidgetState extends State<WaveformWidget>
    with SingleTickerProviderStateMixin {
  late AnimationController _idleController;

  @override
  void initState() {
    super.initState();
    _idleController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1200),
    )..repeat(reverse: true);
  }

  @override
  void dispose() {
    _idleController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        AnimatedBuilder(
          animation: _idleController,
          builder: (_, __) {
            return SizedBox(
              height: 48,
              child: Row(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.center,
                children: List.generate(widget.barCount, (i) {
                  final center = (widget.barCount - 1) / 2;
                  final dist = (i - center).abs() / center;
                  // Height driven by level + idle sine wave
                  final idle = math.sin(
                    _idleController.value * math.pi +
                        i * math.pi / widget.barCount,
                  );
                  final height = widget.active
                      ? math.max(
                          4.0,
                          48.0 *
                              (widget.level * (1 - dist * 0.5) +
                                  0.05 * idle.abs()),
                        )
                      : (4.0 + 8.0 * idle.abs() * (1 - dist * 0.6));

                  return Container(
                    margin: const EdgeInsets.symmetric(horizontal: 2),
                    width: 4,
                    height: height.clamp(4.0, 48.0),
                    decoration: BoxDecoration(
                      color: widget.active
                          ? widget.color
                          : const Color(0xFF374151), // gray-700
                      borderRadius: BorderRadius.circular(2),
                    ),
                  );
                }),
              ),
            );
          },
        ),
        const SizedBox(height: 6),
        Text(
          widget.label,
          style: TextStyle(
            fontSize: 11,
            color: widget.active
                ? Colors.white.withValues(alpha: 0.7)
                : const Color(0xFF6B7280),
            letterSpacing: 0.8,
            fontWeight: FontWeight.w500,
          ),
        ),
      ],
    );
  }
}
