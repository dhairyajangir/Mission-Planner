    case "$label" in
        before-path|after-path)
            xdotool key --clearmodifiers ctrl+a
            xdotool type --clearmodifiers "/evidence/${label%-path}.param"
            ;;
        before-saved|after-saved)
            find "$HOME" -name param.json -type f -exec cp {} "/evidence/${label%-saved}-cache.json" \;
            ;;
    esac
