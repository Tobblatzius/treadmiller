"""
Simple test script to verify Treadmiller functionality.
"""
from datetime import datetime, timezone
from treadmiller.parsers.tcx_parser import TCXParser
from treadmiller.editor import SegmentEditor, Segment
from treadmiller.calculator import Calculator


def test_basic_workflow():
    """Test the basic workflow: parse, edit, write."""
    print("🧪 Testing Treadmiller...\n")

    # 1. Parse example TCX file
    print("1️⃣ Parsing example_treadmill.tcx...")
    parser = TCXParser("example_treadmill.tcx")
    print(f"   ✅ Loaded {len(parser.trackpoints)} trackpoints")

    # Show original data
    start_time, end_time = parser.get_time_range()
    print(f"   ⏱️  Duration: {end_time - start_time}")
    print(f"   ❤️  Heart rates: {[tp.heart_rate for tp in parser.trackpoints[:5]]}...\n")

    # 2. Create segments
    print("2️⃣ Creating segments...")

    # Warm-up: 5 min/km, flat
    segment1 = Segment(
        start_time=datetime(2024, 1, 15, 10, 0, 0, tzinfo=timezone.utc),
        end_time=datetime(2024, 1, 15, 10, 5, 0, tzinfo=timezone.utc),
        pace_min_per_km=6.0,
        incline_percent=0.0
    )

    # Main run: 4:30 min/km, 2% incline
    segment2 = Segment(
        start_time=datetime(2024, 1, 15, 10, 5, 0, tzinfo=timezone.utc),
        end_time=datetime(2024, 1, 15, 10, 25, 0, tzinfo=timezone.utc),
        pace_min_per_km=4.5,
        incline_percent=2.0
    )

    # Cool-down: 6:30 min/km, flat
    segment3 = Segment(
        start_time=datetime(2024, 1, 15, 10, 25, 0, tzinfo=timezone.utc),
        end_time=datetime(2024, 1, 15, 10, 30, 0, tzinfo=timezone.utc),
        pace_min_per_km=6.5,
        incline_percent=0.0
    )

    segments = [segment1, segment2, segment3]
    print(f"   ✅ Created {len(segments)} segments\n")

    # 3. Apply segments
    print("3️⃣ Applying segments...")
    editor = SegmentEditor(parser.trackpoints)
    edited_trackpoints = editor.apply_segments(segments)
    print(f"   ✅ Updated {len(edited_trackpoints)} trackpoints\n")

    # 4. Show summary
    print("4️⃣ Summary:")
    summary = editor.get_summary()
    print(f"   📏 Total distance: {summary['total_distance_km']:.2f} km")
    print(f"   ⏱️  Duration: {summary['duration_minutes']:.1f} minutes")
    print(f"   🏃 Average pace: {Calculator.format_pace(summary['avg_pace_min_per_km'])} /km")
    print(f"   ⛰️  Elevation gain: {summary['total_elevation_gain_m']:.1f} m\n")

    # 5. Verify heart rate preservation
    print("5️⃣ Verifying heart rate preservation...")
    original_hrs = [tp.heart_rate for tp in parser.trackpoints]
    edited_hrs = [tp.heart_rate for tp in edited_trackpoints]
    if original_hrs == edited_hrs:
        print("   ✅ Heart rate data preserved!\n")
    else:
        print("   ❌ Heart rate data changed (ERROR)\n")

    # 6. Write output file
    print("6️⃣ Writing edited file...")
    parser.update_trackpoints(edited_trackpoints)
    parser.write("edited_treadmill.tcx")
    print("   ✅ Saved to edited_treadmill.tcx\n")

    print("✨ Test completed successfully!")
    print("\nYou can now:")
    print("   • Run the Streamlit app: streamlit run app.py")
    print("   • Upload example_treadmill.tcx to test the UI")


if __name__ == "__main__":
    test_basic_workflow()
