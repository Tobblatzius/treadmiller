# Treadmiller

**Fix your treadmill run data for Strava, Garmin, and other platforms.**

When you run on a treadmill with a fitness watch, the GPS-based pace and distance are usually wrong (since you're not actually moving). But your heart rate and time data are correct!

Treadmiller lets you correct the pace and distance based on what your treadmill actually showed, while keeping your heart rate data intact.

## Installation

```bash
pip install -r requirements.txt
```

## Running the App

```bash
streamlit run app.py
```

The app will open in your browser at `http://localhost:8501`

## How to Use

### 1. Export your TCX file

From your fitness platform:
- **Garmin Connect**: Activity > Settings (gear icon) > Export to TCX
- **Polar Flow**: Activity > Export > TCX
- **Strava**: Activity > ... menu > Export Original

### 2. Upload and define segments

1. Upload your TCX file
2. **Drag on the chart** to select time ranges for each segment
3. Enter the pace/speed and incline your treadmill showed
4. Click **Configure** for each segment

**Example segments:**

| Segment | Time | Pace | Incline |
|---------|------|------|---------|
| Warm-up | 00:00 - 05:00 | 6:00 /km | 0% |
| Main run | 05:00 - 25:00 | 4:30 /km | 2% |
| Cool-down | 25:00 - 30:00 | 6:30 /km | 0% |

### 3. Download and re-upload

1. Click **Apply All Segments**
2. Click **Generate Download File**
3. Upload the edited file to Strava, Garmin Connect, etc.

## Tips

- **Segment your run** by different speeds: warm-up, main run, intervals, cool-down
- **Edit times directly** in the segment list if you need precision
- You can enter speed as **pace (min/km)**, **km/h**, or **mph**
- Set **incline %** to add simulated elevation gain
- **Overlapping segments**: Later segments override earlier ones

## Common Treadmill Speeds

| mph | km/h | Pace (min/km) | Description |
|-----|------|---------------|-------------|
| 3.0 | 4.8 | 12:30 | Walking |
| 4.0 | 6.4 | 9:20 | Brisk walk |
| 5.0 | 8.0 | 7:30 | Easy jog |
| 6.0 | 9.7 | 6:12 | Easy run |
| 7.0 | 11.3 | 5:19 | Moderate |
| 8.0 | 12.9 | 4:39 | Tempo |
| 9.0 | 14.5 | 4:08 | Fast |
| 10.0 | 16.1 | 3:44 | Sprint |

## What Gets Changed?

| Data | What happens |
|------|--------------|
| Heart rate | Preserved exactly |
| Time/duration | Preserved exactly |
| Cadence | Preserved exactly |
| Pace/speed | Updated to your values |
| Distance | Recalculated from pace |
| Elevation | Calculated from incline % |

## Troubleshooting

**"Error parsing file"**
- Ensure file is TCX format (not GPX or FIT)
- Check file isn't corrupted

**"Time must be in HH:MM:SS or MM:SS format"**
- Use format like `05:30` or `00:05:30`
- Don't use decimals

**"Trackpoint count mismatch"**
- Restart and re-upload the file

---

Built for runners who love accurate data.
