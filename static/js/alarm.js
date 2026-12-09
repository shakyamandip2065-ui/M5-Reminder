
let alarmEnabled = false;
let audioContext = null;
let firedReminders = new Set();

const enableButton = document.getElementById("enable-alarms");

if (enableButton) {

    enableButton.addEventListener("click", async function () {

        try {
            const AudioContextClass =
                window.AudioContext || window.webkitAudioContext;

            if (AudioContextClass) {
                audioContext = new AudioContextClass();
                await audioContext.resume();
            }

            if ("Notification" in window) {
                await Notification.requestPermission();
            }

            alarmEnabled = true;

            enableButton.textContent = "✓ Alarms Enabled";

        } catch (error) {
            alert("Please allow audio permissions in your browser.");
        }

    });

}

function playAlarm() {

    if (!audioContext || audioContext.state !== "running") {
        return;
    }

    const oscillator = audioContext.createOscillator();
    const gain = audioContext.createGain();

    oscillator.connect(gain);
    gain.connect(audioContext.destination);

    oscillator.frequency.value = 880;
    oscillator.type = "sine";

    gain.gain.setValueAtTime(0.25, audioContext.currentTime);
    gain.gain.exponentialRampToValueAtTime(
        0.001,
        audioContext.currentTime + 1
    );

    oscillator.start();
    oscillator.stop(audioContext.currentTime + 1);
}

function checkReminders() {

    if (!alarmEnabled) {
        return;
    }

    const now = Date.now();

    const reminders = document.querySelectorAll(
        '[data-reminder="true"]'
    );

    reminders.forEach(function (reminder) {

        const due = new Date(reminder.dataset.due).getTime();

        const title = reminder.dataset.title;

        if (
            due <= now &&
            now - due <= 60000 &&
            !firedReminders.has(title + due)
        ) {

            firedReminders.add(title + due);

            playAlarm();

            if (
                "Notification" in window &&
                Notification.permission === "granted"
            ) {

                new Notification("M5 Reminder", {
                    body: "It's time for: " + title
                });

            }

            alert("M5 REMINDER\n\nIt's time for: " + title);

        }

    });

}

setInterval(checkReminders, 2000);
