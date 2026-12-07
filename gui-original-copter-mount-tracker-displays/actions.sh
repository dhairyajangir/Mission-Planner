menu_row 'Camera Gimbal'
xdotool mousemove 1245 765
snapshot mount-menu
act 145 "$row_y" mount
wait_log 'Open MissionPlanner.GCSViews.ConfigurationView.ConfigMount Camera Gimbal'
sleep 3
xdotool mousemove 1245 765
snapshot mount
menu_row 'Antenna Tracker'
xdotool mousemove 1245 765
snapshot tracker-menu
act 145 "$row_y" tracker
wait_log 'Open MissionPlanner.Antenna.TrackerUI Antenna Tracker'
sleep 3
xdotool mousemove 1245 765
snapshot tracker
sleep 8
date -u
