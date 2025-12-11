"""
Custom Plotly component with draggable segment shapes.

Uses Plotly's editable shapes and localStorage for bidirectional communication.
"""
import streamlit.components.v1 as components
import json
from typing import List, Optional, Dict, Any
from datetime import datetime


def format_duration(seconds: float) -> str:
    """Format duration in seconds as MM:SS."""
    mins = int(seconds // 60)
    secs = int(seconds % 60)
    return f"{mins}:{secs:02d}"


def render_draggable_chart(
    fig_json: str,
    segments: List[Any],
    height: int = 850,
    key: str = "draggable_chart"
) -> None:
    """
    Render a Plotly chart with draggable segment shapes.

    Communication back to Streamlit happens via localStorage.
    Use get_chart_events() to retrieve any pending events.

    Args:
        fig_json: JSON string of the base Plotly figure
        segments: List of Segment objects
        height: Chart height in pixels
        key: Unique key for the component
    """

    # Build shapes array from segments
    shapes_json = []
    annotations_json = []

    for i, seg in enumerate(segments):
        is_configured = seg.is_configured() if hasattr(seg, 'is_configured') else False

        # Color based on configuration status
        if is_configured:
            fill_color = "rgba(144, 238, 144, 0.35)"  # Light green
            line_color = "green"
        else:
            fill_color = "rgba(128, 128, 128, 0.35)"  # Gray
            line_color = "gray"

        duration_secs = (seg.end_time - seg.start_time).total_seconds()
        duration_str = format_duration(duration_secs)

        # Add shape for each segment
        shapes_json.append({
            "type": "rect",
            "x0": seg.start_time.isoformat(),
            "x1": seg.end_time.isoformat(),
            "y0": 0,
            "y1": 1,
            "yref": "paper",
            "xref": "x4",  # Reference to bottom x-axis (shared)
            "fillcolor": fill_color,
            "line": {"width": 2, "color": line_color},
            "editable": True,
            "layer": "below",
            "name": f"segment_{i}"
        })

        # Add label annotation
        mid_time = seg.start_time + (seg.end_time - seg.start_time) / 2
        bg_color = "green" if is_configured else "gray"

        annotations_json.append({
            "x": mid_time.isoformat(),
            "y": 1.02,
            "yref": "paper",
            "xref": "x4",
            "text": f"Seg {i+1}, {duration_str}",
            "showarrow": False,
            "font": {"size": 10, "color": "white"},
            "bgcolor": bg_color,
            "borderpad": 3
        })

    # Build delete buttons for each segment
    delete_buttons_json = []
    for i, seg in enumerate(segments):
        delete_buttons_json.append({
            "x": seg.end_time.isoformat(),
            "index": i
        })

    # Create the HTML content with proper escaping
    html_content = f'''
<!DOCTYPE html>
<html>
<head>
    <script src="https://cdn.plot.ly/plotly-2.27.0.min.js"></script>
    <style>
        body {{ margin: 0; padding: 0; font-family: sans-serif; }}
        #chart {{ width: 100%; height: {height}px; cursor: crosshair; }}
        .toolbar {{
            padding: 8px 12px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            display: flex;
            gap: 10px;
            align-items: center;
            border-radius: 8px 8px 0 0;
        }}
        .status {{
            color: white;
            font-size: 13px;
            background: rgba(255,255,255,0.2);
            padding: 6px 12px;
            border-radius: 4px;
        }}
        #dragPreview {{
            position: absolute;
            background: rgba(100, 149, 237, 0.3);
            border: 2px dashed #4169E1;
            pointer-events: none;
            display: none;
            z-index: 1000;
        }}
    </style>
</head>
<body>
    <div class="toolbar">
        <span id="status" class="status">🎯 Click and drag horizontally to create segments | Drag edges to resize</span>
    </div>
    <div id="chart"></div>
    <div id="dragPreview"></div>

    <script>
        var STORAGE_KEY = 'treadmiller_chart_events';

        // Parse the figure JSON
        var figure = {fig_json};
        var shapes = {json.dumps(shapes_json)};
        var annotations = {json.dumps(annotations_json)};
        var deleteButtons = {json.dumps(delete_buttons_json)};

        // Add shapes and annotations to layout
        figure.layout.shapes = shapes;
        if (!figure.layout.annotations) figure.layout.annotations = [];
        figure.layout.annotations = figure.layout.annotations.concat(annotations);

        // Configure for shape editing
        var config = {{
            responsive: true,
            displayModeBar: true,
            modeBarButtonsToRemove: ['lasso2d', 'select2d', 'autoScale2d'],
            displaylogo: false
        }};

        // Update layout settings - pan mode for existing interaction
        figure.layout.dragmode = 'pan';

        // Create the plot
        var gd = document.getElementById('chart');
        Plotly.newPlot(gd, figure.data, figure.layout, config);

        // Make shapes truly editable for resizing
        Plotly.relayout(gd, {{'shapes': shapes.map(function(s) {{
            s.editable = true;
            return s;
        }})}});

        // Drag-to-create state
        var isDragging = false;
        var dragStartX = null;
        var dragStartTime = null;
        var dragPreview = document.getElementById('dragPreview');

        // Get time value from pixel position
        function pixelToTime(pixelX) {{
            var xaxis = gd._fullLayout.xaxis4;  // Bottom x-axis
            if (!xaxis) xaxis = gd._fullLayout.xaxis;
            return xaxis.p2d(pixelX - gd.getBoundingClientRect().left);
        }}

        // Check if click is on plot area (not on a shape edge)
        function isOnPlotArea(e) {{
            var target = e.target;
            // Check if we're clicking on a drag handle or shape edge
            if (target.classList.contains('drag') ||
                target.classList.contains('shapelayer') ||
                target.closest('.shapelayer')) {{
                return false;
            }}
            return true;
        }}

        // Mouse down - start drag
        gd.addEventListener('mousedown', function(e) {{
            // Only start drag on left click and on plot area
            if (e.button !== 0) return;

            var rect = gd.getBoundingClientRect();
            var plotArea = gd._fullLayout._plots.xy4 || gd._fullLayout._plots.xy;

            if (!plotArea) return;

            var plotLeft = rect.left + plotArea.x;
            var plotRight = plotLeft + plotArea.width;
            var plotTop = rect.top + plotArea.y;
            var plotBottom = plotTop + plotArea.height;

            // Check if click is within plot area
            if (e.clientX >= plotLeft && e.clientX <= plotRight &&
                e.clientY >= plotTop && e.clientY <= plotBottom) {{

                isDragging = true;
                dragStartX = e.clientX;
                dragStartTime = pixelToTime(e.clientX);

                // Position preview
                dragPreview.style.left = e.clientX + 'px';
                dragPreview.style.top = plotTop + 'px';
                dragPreview.style.width = '0px';
                dragPreview.style.height = (plotBottom - plotTop) + 'px';
                dragPreview.style.display = 'block';

                document.getElementById('status').textContent = '📏 Dragging... Release to create segment';
                document.getElementById('status').style.background = 'rgba(76, 175, 80, 0.6)';

                e.preventDefault();
            }}
        }});

        // Mouse move - update preview
        document.addEventListener('mousemove', function(e) {{
            if (!isDragging) return;

            var currentX = e.clientX;
            var left = Math.min(dragStartX, currentX);
            var width = Math.abs(currentX - dragStartX);

            dragPreview.style.left = left + 'px';
            dragPreview.style.width = width + 'px';

            // Show time range in status
            var endTime = pixelToTime(currentX);
            var startT = new Date(dragStartTime);
            var endT = new Date(endTime);
            if (startT > endT) {{
                var temp = startT; startT = endT; endT = temp;
            }}
            var duration = Math.round((endT - startT) / 1000);
            document.getElementById('status').textContent = '📏 Duration: ' + duration + 's - Release to create';
        }});

        // Mouse up - finish drag
        document.addEventListener('mouseup', function(e) {{
            if (!isDragging) return;

            isDragging = false;
            dragPreview.style.display = 'none';

            var endTime = pixelToTime(e.clientX);
            var startTime = dragStartTime;

            // Ensure start < end
            if (new Date(endTime) < new Date(startTime)) {{
                var temp = startTime;
                startTime = endTime;
                endTime = temp;
            }}

            // Only create if drag was significant (> 10 pixels)
            var dragDistance = Math.abs(e.clientX - dragStartX);
            if (dragDistance > 10) {{
                // Send new segment to Streamlit
                sendEvent({{
                    type: 'new_segment',
                    start: startTime,
                    end: endTime,
                    timestamp: Date.now()
                }});

                document.getElementById('status').textContent = '✅ Segment created! Click Refresh below to apply.';
                document.getElementById('status').style.background = 'rgba(76, 175, 80, 0.6)';

                setTimeout(function() {{
                    document.getElementById('status').textContent = '🎯 Click and drag horizontally to create segments | Drag edges to resize';
                    document.getElementById('status').style.background = 'rgba(255,255,255,0.2)';
                }}, 3000);
            }} else {{
                document.getElementById('status').textContent = '🎯 Click and drag horizontally to create segments | Drag edges to resize';
                document.getElementById('status').style.background = 'rgba(255,255,255,0.2)';
            }}

            dragStartX = null;
            dragStartTime = null;
        }});

        // Handle shape drag events (relayout) for resizing existing segments
        gd.on('plotly_relayout', function(eventData) {{
            console.log('relayout event:', eventData);

            // Check for shape updates
            var updatedSegments = [];

            for (var key in eventData) {{
                if (key.startsWith('shapes[')) {{
                    // Extract index: shapes[0].x0 -> 0
                    var match = key.match(/shapes\\[(\\d+)\\]\\.(x0|x1)/);
                    if (match) {{
                        var shapeIdx = parseInt(match[1]);
                        var prop = match[2];
                        var value = eventData[key];

                        var existing = updatedSegments.find(u => u.index === shapeIdx);
                        if (!existing) {{
                            existing = {{ index: shapeIdx }};
                            updatedSegments.push(existing);
                        }}
                        existing[prop] = value;
                    }}
                }}
            }}

            if (updatedSegments.length > 0) {{
                sendEvent({{
                    type: 'segment_resize',
                    segments: updatedSegments,
                    timestamp: Date.now()
                }});

                document.getElementById('status').textContent = '✅ Segment resized! Click Refresh to apply.';
                document.getElementById('status').style.background = 'rgba(76, 175, 80, 0.6)';
                setTimeout(function() {{
                    document.getElementById('status').textContent = '🎯 Click and drag horizontally to create segments | Drag edges to resize';
                    document.getElementById('status').style.background = 'rgba(255,255,255,0.2)';
                }}, 3000);
            }}
        }});

        // Handle clicks for delete buttons
        gd.on('plotly_click', function(eventData) {{
            var clickedPoint = eventData.points[0];

            if (clickedPoint.customdata && typeof clickedPoint.customdata === 'string' &&
                clickedPoint.customdata.startsWith('delete_')) {{
                var segIdx = parseInt(clickedPoint.customdata.split('_')[1]);
                sendEvent({{
                    type: 'segment_delete',
                    index: segIdx,
                    timestamp: Date.now()
                }});

                document.getElementById('status').textContent = '🗑️ Segment deleted! Click Refresh to apply.';
                setTimeout(function() {{
                    document.getElementById('status').textContent = '🎯 Click and drag horizontally to create segments | Drag edges to resize';
                    document.getElementById('status').style.background = 'rgba(255,255,255,0.2)';
                }}, 2000);
            }}
        }});

        function formatTime(isoString) {{
            try {{
                var d = new Date(isoString);
                return d.toLocaleTimeString();
            }} catch(e) {{
                return isoString;
            }}
        }}

        // Function to send data to Streamlit via localStorage
        function sendEvent(eventData) {{
            console.log('Sending event:', eventData);

            var existing = [];
            try {{
                var stored = localStorage.getItem(STORAGE_KEY);
                if (stored) {{
                    existing = JSON.parse(stored);
                }}
            }} catch(e) {{
                console.log('Error reading localStorage:', e);
            }}

            existing.push(eventData);
            localStorage.setItem(STORAGE_KEY, JSON.stringify(existing));
            console.log('Events in localStorage:', existing);
        }}
    </script>
</body>
</html>
'''

    # Render the component
    components.html(html_content, height=height + 50, scrolling=False)


def get_chart_events_js() -> str:
    """
    Return JavaScript code to read and clear chart events from localStorage.
    Use with streamlit_js_eval.
    """
    return """
    (function() {
        var STORAGE_KEY = 'treadmiller_chart_events';
        var events = localStorage.getItem(STORAGE_KEY);
        localStorage.removeItem(STORAGE_KEY);
        return events;
    })()
    """
