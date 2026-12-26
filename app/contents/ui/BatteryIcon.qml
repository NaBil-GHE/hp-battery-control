pragma Singleton
import QtQuick

QtObject {
    function name(info) {
        if (!info || info.capacity_percent === null) return "battery-missing"
        const level = String(Math.round(info.capacity_percent / 10) * 10).padStart(3, "0")
        return "battery-" + level + (info.status === "Charging" ? "-charging" : "")
    }
}
