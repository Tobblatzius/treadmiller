"""
Treadmiller - Treadmill TCX File Editor

A Streamlit app for editing pace and incline data in TCX files from treadmill runs,
while preserving heart rate and time data.
"""
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime, timedelta, timezone
from io import BytesIO
import tempfile
import os

from treadmiller.parsers.tcx_parser import TCXParser
from treadmiller.editor import SegmentEditor, Segment
from treadmiller.calculator import Calculator


st.set_page_config(
    page_title="Treadmiller - Treadmill TCX Editor",
    page_icon="🏃",
    layout="wide"
)

st.title("🏃 Treadmiller - Treadmill TCX Editor")
st.markdown("""
Edit pace and incline data in your treadmill TCX files while preserving heart rate and time data.
**Drag horizontally** on the chart to create segments.
""")


def format_time(dt: datetime) -> str:
    """Format datetime for display."""
    return dt.strftime("%H:%M:%S")


def seconds_since_start(dt: datetime, start: datetime) -> float:
    """Calculate seconds elapsed since start."""
    return (dt - start).total_seconds()


def format_duration(seconds: float) -> str:
    """Format duration in seconds as MM:SS."""
    mins = int(seconds // 60)
    secs = int(seconds % 60)
    return f"{mins}:{secs:02d}"


def create_interactive_chart(trackpoints, start_time, segments=None):
    """Create interactive plotly chart with all data, segment regions, and box select."""
    if not trackpoints:
        return None, [], []

    # Sample data for performance (show every 2nd point if more than 100 points)
    if len(trackpoints) > 100:
        sample_rate = 2
        sampled_trackpoints = trackpoints[::sample_rate]
    else:
        sampled_trackpoints = trackpoints

    # Prepare data
    times = []
    time_labels = []
    hr_data = []
    cadence_data = []
    pace_data = []
    pace_labels = []
    distance_data = []

    for i, tp in enumerate(sampled_trackpoints):
        times.append(tp.time)
        time_labels.append(format_time(tp.time))
        hr_data.append(tp.heart_rate if tp.heart_rate else None)
        cadence_data.append(tp.cadence * 2 if tp.cadence else None)

        if tp.speed_ms and tp.speed_ms > 0:
            pace = Calculator.speed_ms_to_pace_min_per_km(tp.speed_ms)
            pace_data.append(pace)
            pace_labels.append(Calculator.format_pace(pace))
        else:
            pace_data.append(None)
            pace_labels.append(None)

        distance_data.append(tp.distance_meters / 1000 if tp.distance_meters else None)

    # Create subplots
    fig = make_subplots(
        rows=4, cols=1,
        shared_xaxes=True,
        vertical_spacing=0.05,
        subplot_titles=('Heart Rate (bpm)', 'Cadence (spm)', 'Pace (min/km)', 'Distance (km)')
    )

    # Add data traces
    fig.add_trace(go.Scattergl(x=times, y=hr_data, name='Heart Rate', mode='lines+markers',
        line=dict(color='red', width=2), marker=dict(size=3), customdata=time_labels,
        hovertemplate='<b>Time:</b> %{customdata}<br><b>HR:</b> %{y} bpm<extra></extra>'), row=1, col=1)

    fig.add_trace(go.Scattergl(x=times, y=cadence_data, name='Cadence', mode='lines+markers',
        line=dict(color='blue', width=2), marker=dict(size=3), customdata=time_labels,
        hovertemplate='<b>Time:</b> %{customdata}<br><b>Cadence:</b> %{y} spm<extra></extra>'), row=2, col=1)

    fig.add_trace(go.Scattergl(x=times, y=pace_data, name='Pace', mode='lines+markers',
        line=dict(color='green', width=2), marker=dict(size=3),
        customdata=[[time_labels[i], pace_labels[i]] for i in range(len(times))],
        hovertemplate='<b>Time:</b> %{customdata[0]}<br><b>Pace:</b> %{customdata[1]} /km<extra></extra>'), row=3, col=1)

    fig.add_trace(go.Scattergl(x=times, y=distance_data, name='Distance', mode='lines+markers',
        line=dict(color='purple', width=2), marker=dict(size=3), customdata=time_labels,
        hovertemplate='<b>Time:</b> %{customdata}<br><b>Distance:</b> %{y:.2f} km<extra></extra>'), row=4, col=1)

    # Add segment regions
    if segments:
        for i, seg in enumerate(segments):
            is_configured = seg.is_configured()

            # Styling based on state
            if is_configured:
                fill_color = "rgba(144, 238, 144, 0.3)"
                line_color = "green"
            else:
                fill_color = "rgba(128, 128, 128, 0.3)"
                line_color = "gray"

            duration_secs = (seg.end_time - seg.start_time).total_seconds()
            duration_str = format_duration(duration_secs)

            # Add segment rectangles
            for row in range(1, 5):
                fig.add_vrect(x0=seg.start_time, x1=seg.end_time, fillcolor=fill_color,
                    layer="below", line_width=1, line_color=line_color, row=row, col=1)

            # Segment label
            mid_time = seg.start_time + (seg.end_time - seg.start_time) / 2
            bg_color = "green" if is_configured else "gray"

            fig.add_annotation(x=mid_time, y=1.02, yref="paper", text=f"Seg {i+1}, {duration_str}",
                showarrow=False, font=dict(size=10, color="white"), bgcolor=bg_color, borderpad=3)

    # Update layout - enable horizontal box select for creating segments
    # Y-axes set to autorange so they rescale when zooming on x
    fig.update_layout(
        height=800, showlegend=False, hovermode='x unified',
        dragmode='select', selectdirection='h',
    )

    fig.update_xaxes(tickformat='%H:%M:%S')
    fig.update_xaxes(title_text="Time", row=4, col=1)

    # Configure y-axes to autorange (rescale to visible data)
    # fixedrange=False allows y to adjust, autorange=True enables auto-fit
    fig.update_yaxes(autorange=True, fixedrange=False, row=1, col=1)
    fig.update_yaxes(autorange=True, fixedrange=False, row=2, col=1)
    fig.update_yaxes(autorange="reversed", fixedrange=False, row=3, col=1)  # Pace is reversed
    fig.update_yaxes(autorange=True, fixedrange=False, row=4, col=1)

    return fig, times, sampled_trackpoints


# Initialize session state
if 'parser' not in st.session_state:
    st.session_state.parser = None
if 'segments' not in st.session_state:
    st.session_state.segments = []
if 'edited_trackpoints' not in st.session_state:
    st.session_state.edited_trackpoints = None
if 'configuring_segment_index' not in st.session_state:
    st.session_state.configuring_segment_index = None


def render_segment_configuration_panel(segment_index: int):
    """Render the configuration panel for a segment with real-time feedback."""
    segment = st.session_state.segments[segment_index]
    duration_seconds = (segment.end_time - segment.start_time).total_seconds()

    st.markdown(f"### Configure Segment {segment_index + 1}")
    st.markdown(f"**Time:** {format_time(segment.start_time)} - {format_time(segment.end_time)} ({duration_seconds:.0f}s)")

    # Determine default input mode and values based on existing segment configuration
    default_mode_index = 0  # Default to km/h
    default_kmh = 10.0
    default_mph = 6.0
    default_pace = "5:00"
    default_distance = 1.0
    default_incline = segment.incline_percent if segment.incline_percent else 0.0

    if segment.is_configured():
        # Load existing values
        existing_speed_ms = segment.get_speed_ms()
        default_kmh = Calculator.speed_ms_to_kmh(existing_speed_ms)
        default_mph = Calculator.speed_ms_to_mph(existing_speed_ms)
        default_pace = Calculator.format_pace(Calculator.speed_ms_to_pace_min_per_km(existing_speed_ms))
        default_distance = (existing_speed_ms * duration_seconds) / 1000  # km

        # Determine which mode was used originally
        if segment.speed_kmh is not None:
            default_mode_index = 0  # km/h
        elif segment.speed_mph is not None:
            default_mode_index = 1  # mph
        elif segment.pace_min_per_km is not None:
            default_mode_index = 2  # Pace
        elif segment.distance_meters is not None:
            default_mode_index = 3  # Distance
            default_distance = segment.distance_meters / 1000

    # Input mode selection
    input_mode = st.radio(
        "Define by:",
        ["Speed (km/h)", "Speed (mph)", "Pace (min/km)", "Distance (km)"],
        index=default_mode_index,
        horizontal=True,
        key=f"input_mode_{segment_index}"
    )

    col1, col2 = st.columns(2)

    speed_ms = 0.0

    with col1:
        if input_mode == "Speed (km/h)":
            speed_kmh = st.number_input(
                "Speed (km/h)",
                min_value=0.1,
                max_value=30.0,
                value=default_kmh,
                step=0.1,
                key=f"speed_kmh_{segment_index}"
            )
            speed_ms = Calculator.kmh_to_speed_ms(speed_kmh)
        elif input_mode == "Speed (mph)":
            speed_mph = st.number_input(
                "Speed (mph)",
                min_value=0.1,
                max_value=20.0,
                value=default_mph,
                step=0.1,
                key=f"speed_mph_{segment_index}"
            )
            speed_ms = Calculator.mph_to_speed_ms(speed_mph)
        elif input_mode == "Pace (min/km)":
            pace_str = st.text_input(
                "Pace (MM:SS per km)",
                value=default_pace,
                key=f"pace_{segment_index}"
            )
            try:
                pace = Calculator.parse_pace(pace_str)
                speed_ms = Calculator.pace_to_speed_ms(pace)
            except:
                speed_ms = 0.0
                st.warning("Invalid pace format. Use MM:SS")
        else:  # Distance
            distance_km = st.number_input(
                "Distance (km)",
                min_value=0.01,
                max_value=50.0,
                value=default_distance,
                step=0.1,
                key=f"distance_{segment_index}"
            )
            if duration_seconds > 0:
                speed_ms = (distance_km * 1000) / duration_seconds

    with col2:
        incline = st.number_input(
            "Incline (%)",
            min_value=0.0,
            max_value=100.0,
            value=default_incline,
            step=0.5,
            key=f"incline_{segment_index}"
        )

    # Real-time calculated feedback
    if speed_ms > 0:
        pace_val = Calculator.speed_ms_to_pace_min_per_km(speed_ms)
        calc_kmh = Calculator.speed_ms_to_kmh(speed_ms)
        calc_mph = Calculator.speed_ms_to_mph(speed_ms)
        distance_m = Calculator.calculate_distance_meters(speed_ms, duration_seconds)
        elevation = Calculator.incline_to_altitude_gain(incline, distance_m)

        st.markdown("**Calculated Values:**")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Pace", f"{Calculator.format_pace(pace_val)}/km")
        c2.metric("Speed", f"{calc_kmh:.1f} km/h")
        c3.metric("Distance", f"{distance_m/1000:.2f} km")
        c4.metric("Elev. Gain", f"+{elevation:.1f} m")

    # Save/Cancel buttons
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Save", type="primary", key=f"save_{segment_index}", use_container_width=True):
            if speed_ms > 0:
                # Update the segment based on input mode
                if input_mode == "Speed (km/h)":
                    st.session_state.segments[segment_index] = Segment(
                        start_time=segment.start_time,
                        end_time=segment.end_time,
                        speed_kmh=calc_kmh,
                        incline_percent=incline
                    )
                elif input_mode == "Speed (mph)":
                    st.session_state.segments[segment_index] = Segment(
                        start_time=segment.start_time,
                        end_time=segment.end_time,
                        speed_mph=calc_mph,
                        incline_percent=incline
                    )
                elif input_mode == "Pace (min/km)":
                    st.session_state.segments[segment_index] = Segment(
                        start_time=segment.start_time,
                        end_time=segment.end_time,
                        pace_min_per_km=pace_val,
                        incline_percent=incline
                    )
                else:  # Distance
                    st.session_state.segments[segment_index] = Segment(
                        start_time=segment.start_time,
                        end_time=segment.end_time,
                        speed_kmh=calc_kmh,
                        incline_percent=incline,
                        distance_meters=distance_m
                    )
                st.session_state.configuring_segment_index = None
                st.rerun()

    with col2:
        if st.button("Cancel", key=f"cancel_{segment_index}", use_container_width=True):
            st.session_state.configuring_segment_index = None
            st.rerun()


def parse_time_input(time_str: str, reference_date: datetime) -> datetime:
    """Parse a time string HH:MM:SS and combine with reference date."""
    parts = time_str.strip().split(':')
    if len(parts) == 3:
        h, m, s = int(parts[0]), int(parts[1]), int(parts[2])
    elif len(parts) == 2:
        h, m, s = int(parts[0]), int(parts[1]), 0
    else:
        raise ValueError("Invalid time format")
    return reference_date.replace(hour=h, minute=m, second=s, microsecond=0)


def render_segment_list():
    """Render the list of segments with status and action buttons."""
    if not st.session_state.segments:
        st.info("No segments defined yet. Drag on the chart to select a time range.")
        return

    st.markdown("### Segments")

    # Get reference date for parsing times
    if st.session_state.parser:
        start_time, _ = st.session_state.parser.get_time_range()
    else:
        start_time = datetime.now()

    for i, seg in enumerate(st.session_state.segments):
        is_configured = seg.is_configured()
        is_being_configured = st.session_state.configuring_segment_index == i

        # Calculate duration
        duration_secs = (seg.end_time - seg.start_time).total_seconds()
        duration_str = format_duration(duration_secs)

        # Create row layout with editable time fields
        col_label, col_start, col_dash, col_end, col_info, col_edit, col_del = st.columns([1.5, 1.5, 0.3, 1.5, 3, 1, 1])

        with col_label:
            st.markdown(f"**Seg {i+1}** ({duration_str})")

        with col_start:
            new_start = st.text_input(
                "Start",
                value=format_time(seg.start_time),
                key=f"seg_start_{i}",
                label_visibility="collapsed"
            )

        with col_dash:
            st.markdown("<div style='text-align:center; padding-top:5px;'>-</div>", unsafe_allow_html=True)

        with col_end:
            new_end = st.text_input(
                "End",
                value=format_time(seg.end_time),
                key=f"seg_end_{i}",
                label_visibility="collapsed"
            )

        # Check if times were changed and update segment
        try:
            parsed_start = parse_time_input(new_start, start_time)
            parsed_end = parse_time_input(new_end, start_time)

            # Preserve timezone if original had one
            if seg.start_time.tzinfo is not None:
                parsed_start = parsed_start.replace(tzinfo=seg.start_time.tzinfo)
                parsed_end = parsed_end.replace(tzinfo=seg.end_time.tzinfo)

            # Only update if times actually changed
            if parsed_start != seg.start_time or parsed_end != seg.end_time:
                if parsed_end > parsed_start:
                    # Check for overlap with other segments
                    overlaps, overlap_idx = check_overlap(parsed_start, parsed_end, st.session_state.segments, exclude_index=i)
                    if not overlaps:
                        # Update segment with new times, preserving other properties
                        st.session_state.segments[i] = Segment(
                            start_time=parsed_start,
                            end_time=parsed_end,
                            speed_kmh=seg.speed_kmh,
                            speed_mph=seg.speed_mph,
                            pace_min_per_km=seg.pace_min_per_km,
                            distance_meters=seg.distance_meters,
                            incline_percent=seg.incline_percent
                        )
                        st.session_state.edited_trackpoints = None  # Clear edited data
                        st.rerun()
        except (ValueError, AttributeError):
            pass  # Invalid input, ignore

        with col_info:
            if is_configured:
                speed_ms = seg.get_speed_ms()
                pace = Calculator.speed_ms_to_pace_min_per_km(speed_ms)
                kmh = Calculator.speed_ms_to_kmh(speed_ms)
                st.markdown(f"{Calculator.format_pace(pace)}/km ({kmh:.1f} km/h), {seg.incline_percent:.1f}%")
            else:
                st.markdown("*Not configured*")

        with col_edit:
            if is_configured and not is_being_configured:
                if st.button("Edit", key=f"edit_btn_{i}"):
                    st.session_state.configuring_segment_index = i
                    st.rerun()
            elif not is_configured and not is_being_configured:
                if st.button("Configure", key=f"config_btn_{i}", type="primary"):
                    st.session_state.configuring_segment_index = i
                    st.rerun()

        with col_del:
            if st.button("Delete", key=f"del_btn_{i}"):
                st.session_state.segments.pop(i)
                if st.session_state.configuring_segment_index == i:
                    st.session_state.configuring_segment_index = None
                elif st.session_state.configuring_segment_index is not None and st.session_state.configuring_segment_index > i:
                    st.session_state.configuring_segment_index -= 1
                st.session_state.edited_trackpoints = None
                st.rerun()

        # Show configuration panel if this segment is being configured
        if is_being_configured:
            with st.container():
                st.markdown("---")
                render_segment_configuration_panel(i)
                st.markdown("---")


# File upload section
st.header("1. Upload TCX File")
uploaded_file = st.file_uploader("Choose a TCX file from your treadmill run", type=['tcx'])

if uploaded_file is not None:
    # Parse the file
    with tempfile.NamedTemporaryFile(delete=False, suffix='.tcx') as tmp_file:
        tmp_file.write(uploaded_file.getvalue())
        tmp_path = tmp_file.name

    try:
        parser = TCXParser(tmp_path)
        st.session_state.parser = parser

        st.success(f"Loaded {len(parser.trackpoints)} trackpoints")

        # Display file info
        start_time, end_time = parser.get_time_range()
        duration = end_time - start_time

        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Start Time", format_time(start_time))
        with col2:
            st.metric("End Time", format_time(end_time))
        with col3:
            st.metric("Duration", str(duration).split('.')[0])

    except Exception as e:
        st.error(f"Error parsing file: {str(e)}")
    finally:
        os.unlink(tmp_path)


def check_overlap(new_start, new_end, segments, exclude_index=None):
    """Check if a new segment would overlap with existing segments."""
    for i, seg in enumerate(segments):
        if exclude_index is not None and i == exclude_index:
            continue
        # Check for overlap: segments overlap if one starts before the other ends
        if new_start < seg.end_time and new_end > seg.start_time:
            return True, i
    return False, None


def find_segment_at_time(click_time, segments):
    """Find which segment contains a given time."""
    for i, seg in enumerate(segments):
        if seg.start_time <= click_time <= seg.end_time:
            return i
    return None


# Segment definition UI
if st.session_state.parser is not None:
    st.header("2. Define Segments")

    start_time, end_time = st.session_state.parser.get_time_range()

    st.markdown("**Drag horizontally** on the chart to select a time range and create a segment. Use the zoom tool in the toolbar to zoom, or scroll to zoom on x-axis.")

    # Create chart
    fig, times, trackpoints_list = create_interactive_chart(
        st.session_state.parser.trackpoints,
        start_time,
        st.session_state.segments
    )

    # Plotly config for zoom behavior
    plotly_config = {
        'scrollZoom': True,  # Enable scroll wheel zoom
        'displayModeBar': True,
        'modeBarButtonsToAdd': ['zoomIn2d', 'zoomOut2d', 'autoScale2d'],
        'displaylogo': False
    }

    # Display chart with selection enabled
    selection = st.plotly_chart(
        fig, width='stretch', key="main_chart",
        on_select="rerun", config=plotly_config
    )

    # Handle box selection (creating new segment)
    if selection and hasattr(selection, 'selection') and selection.selection:
        box_data = selection.selection.get('box', [])
        if box_data:
            box = box_data[0]
            x_range = box.get('x', [])
            if len(x_range) >= 2:
                try:
                    from dateutil import parser as date_parser
                    sel_start = date_parser.parse(x_range[0])
                    sel_end = date_parser.parse(x_range[1])

                    if sel_start > sel_end:
                        sel_start, sel_end = sel_end, sel_start

                    if start_time.tzinfo is not None and sel_start.tzinfo is None:
                        sel_start = sel_start.replace(tzinfo=start_time.tzinfo)
                        sel_end = sel_end.replace(tzinfo=start_time.tzinfo)

                    overlaps, overlap_idx = check_overlap(sel_start, sel_end, st.session_state.segments)

                    if overlaps:
                        st.error(f"Selection overlaps with Segment {overlap_idx + 1}. Segments cannot overlap.")
                    else:
                        new_segment = Segment(start_time=sel_start, end_time=sel_end, incline_percent=0.0)
                        st.session_state.segments.append(new_segment)
                        st.session_state.configuring_segment_index = len(st.session_state.segments) - 1
                        st.rerun()
                except Exception as e:
                    st.error(f"Error processing selection: {str(e)}")

    # Alternative: Manual time entry (collapsed by default)
    with st.expander("Or enter times manually"):
        col1, col2, col3 = st.columns([2, 2, 2])

        with col1:
            range_start = st.text_input(
                "Start Time (HH:MM:SS)",
                value="00:00:00",
                key="range_start_input"
            )

        with col2:
            range_end = st.text_input(
                "End Time (HH:MM:SS)",
                value=format_time(end_time) if end_time else "00:05:00",
                key="range_end_input"
            )

        with col3:
            if st.button("Add Segment", type="primary", use_container_width=True, key="manual_add"):
                try:
                    parts_start = range_start.split(':')
                    h, m, s = map(int, parts_start)
                    seg_start_dt = start_time.replace(hour=h, minute=m, second=s, microsecond=0)

                    parts_end = range_end.split(':')
                    h, m, s = map(int, parts_end)
                    seg_end_dt = start_time.replace(hour=h, minute=m, second=s, microsecond=0)

                    if seg_end_dt <= seg_start_dt:
                        st.error("End time must be after start time")
                    else:
                        overlaps, overlap_idx = check_overlap(seg_start_dt, seg_end_dt, st.session_state.segments)
                        if overlaps:
                            st.error(f"Selection overlaps with Segment {overlap_idx + 1}. Segments cannot overlap.")
                        else:
                            new_segment = Segment(
                                start_time=seg_start_dt,
                                end_time=seg_end_dt,
                                incline_percent=0.0
                            )
                            st.session_state.segments.append(new_segment)
                            st.session_state.configuring_segment_index = len(st.session_state.segments) - 1
                            st.rerun()
                except Exception as e:
                    st.error(f"Invalid time format: {str(e)}")

    st.markdown("---")

    # Render the segment list
    render_segment_list()

    # Apply segments button
    if st.session_state.segments:
        # Check if all segments are configured
        all_configured = all(seg.is_configured() for seg in st.session_state.segments)

        st.markdown("---")
        col1, col2 = st.columns([1, 4])

        with col1:
            if st.button("Clear All", use_container_width=True):
                st.session_state.segments = []
                st.session_state.edited_trackpoints = None
                st.session_state.configuring_segment_index = None
                st.rerun()

        with col2:
            if all_configured:
                if st.button("Apply All Segments", type="primary", use_container_width=True):
                    try:
                        editor = SegmentEditor(st.session_state.parser.trackpoints)
                        edited_trackpoints = editor.apply_segments(st.session_state.segments)
                        st.session_state.edited_trackpoints = edited_trackpoints
                        st.success("Segments applied successfully!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error applying segments: {str(e)}")
            else:
                st.warning("Configure all segments before applying")


# Show results
if st.session_state.edited_trackpoints is not None:
    st.header("3. Results & Preview")

    editor = SegmentEditor(st.session_state.parser.trackpoints)
    editor.edited_trackpoints = st.session_state.edited_trackpoints
    summary = editor.get_summary()

    # Display summary
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total Distance", f"{summary['total_distance_km']:.2f} km")
    with col2:
        st.metric("Duration", f"{summary['duration_minutes']:.1f} min")
    with col3:
        st.metric("Avg Pace", Calculator.format_pace(summary['avg_pace_min_per_km']))
    with col4:
        st.metric("Elevation Gain", f"{summary['total_elevation_gain_m']:.0f} m")

    # Show edited chart
    st.subheader("📊 Updated Activity Data")
    start_time, _ = st.session_state.parser.get_time_range()
    fig_edited, _, _ = create_interactive_chart(
        st.session_state.edited_trackpoints,
        start_time,
        st.session_state.segments
    )
    st.plotly_chart(fig_edited, width='stretch', key="edited_chart")

    # Download section
    st.header("4. Download Edited File")

    if st.button("📥 Generate Download File", type="primary"):
        try:
            # Update parser with edited trackpoints
            st.session_state.parser.update_trackpoints(st.session_state.edited_trackpoints)

            # Write to temporary file
            with tempfile.NamedTemporaryFile(delete=False, suffix='.tcx') as tmp_file:
                tmp_path = tmp_file.name

            st.session_state.parser.write(tmp_path)

            # Read file for download
            with open(tmp_path, 'rb') as f:
                tcx_data = f.read()

            os.unlink(tmp_path)

            # Offer download
            st.download_button(
                label="📥 Download Edited TCX File",
                data=tcx_data,
                file_name="edited_treadmill_run.tcx",
                mime="application/xml"
            )

        except Exception as e:
            st.error(f"Error generating file: {str(e)}")


# Footer
st.markdown("---")
st.markdown("""
<div style='text-align: center'>
    <p>Treadmiller - Edit treadmill TCX files with ease</p>
    <p style='font-size: 0.8em; color: gray;'>Click charts to select segments • Preserves HR & cadence • Recalculates distance</p>
</div>
""", unsafe_allow_html=True)
