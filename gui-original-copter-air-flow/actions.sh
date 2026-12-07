act 145 552 airspeed
wait_log 'Open MissionPlanner.GCSViews.ConfigurationView.ConfigHWAirspeed Airspeed'
sleep 3
xdotool mousemove 1250 775
snapshot airspeed
act 145 583 px4flow
wait_log 'Open MissionPlanner.GCSViews.ConfigurationView.ConfigHWPX4Flow PX4Flow'
sleep 3
xdotool mousemove 1250 775
snapshot px4flow
sleep 7
date -u
