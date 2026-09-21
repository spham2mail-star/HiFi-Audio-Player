#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

// OLED Screen Setup
#define SCREEN_WIDTH 128
#define SCREEN_HEIGHT 64
#define OLED_SDA 21
#define OLED_SCL 14
Adafruit_SSD1306 display(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, -1);

// Joystick Pin Definitions
#define JOY_X  35   // NEW: Horizontal Axis for Back navigation
#define JOY_Y  34   // Vertical Axis for Up/Down scrolling
#define JOY_SW 15   // Click button for Select/Pause

// --- Mock Data Structures for UI Testing ---
const char* playlists[] = { "Classic Rock", "Synthwave", "Chill Beats" };
const int totalPlaylists = 3;

const char* tracks[3][3] = {
  { "01. Bohemian Rhapsody", "02. Comfortably Numb", "03. Back in Black" },
  { "01. Resonance", "02. Nightcall", "03. Midnight City" },
  { "01. Morning Coffee", "02. Rainy Days", "03. Sunset Drive" }
};
const int totalTracksPerPlaylist = 3;

// Spotify-style synchronized lyric lines mapped to fake "playback seconds"
struct LyricLine {
  int timeSeconds;
  const char* text;
};

// Simple sample lyrics for the current song
LyricLine mockLyrics[] = {
  { 0,  "[Instrumental Intro]" },
  { 4,  "Is this the real life?" },
  { 8,  "Is this just fantasy?" },
  { 12, "Caught in a landslide..." },
  { 16, "No escape from reality" },
  { 20, "Open your eyes," },
  { 24, "Look up to the skies..." }
};
const int totalLyricLines = 7;

// --- System State Variables ---
int currentScreen = 0;      // 0 = Playlists, 1 = Tracks, 2 = Now Playing
int selectedPlaylist = 0;
int selectedTrack = 0;
int systemVolume = 12;
bool isPlaying = false;

// Simulated track time variables for testing lyric scroll
unsigned long trackStartTime = 0;
int simulatedElapsedSeconds = 0;
int lastSavedSeconds = -1;

// --- Input Tuning & Debouncing Variables ---
bool lastButtonState = HIGH;
unsigned long lastButtonPress = 0;
unsigned long lastJoystickMove = 0;
const int joystickThreshold = 250; // Snappy 250ms interval for scrolling

void updateScreen();
void handleJoystickInput();

void setup() {
  Serial.begin(115200);
  
  Wire.begin(OLED_SDA, OLED_SCL);
  if(!display.begin(SSD1306_SWITCHCAPVCC, 0x3C)) {
    Serial.println("OLED failed");
    return;
  }

  pinMode(JOY_SW, INPUT_PULLUP);
  updateScreen();
}

void loop() {
  handleJoystickInput();

  // If music is playing, simulate time progression to auto-scroll lyrics
  if (currentScreen == 2 && isPlaying) {
    simulatedElapsedSeconds = (millis() - trackStartTime) / 1000;
    
    // Only refresh the screen when the second changes to avoid flickering
    if (simulatedElapsedSeconds != lastSavedSeconds) {
      lastSavedSeconds = simulatedElapsedSeconds;
      updateScreen();
    }
  }
}

void handleJoystickInput() {
  int xVal = analogRead(JOY_X);
  int yVal = analogRead(JOY_Y);
  bool buttonState = digitalRead(JOY_SW);
  unsigned long currentTime = millis();

  // 1. HANDLE MECHANICAL SCROLLING (Y-AXIS) & BACK ACTIONS (X-AXIS)
  if (currentTime - lastJoystickMove > joystickThreshold) {
    
    // --- TILT LEFT (X-Axis drops to 0): Global Back Button ---
    if (xVal < 1200) {
      if (currentScreen == 1) {
        currentScreen = 0; // Back to Playlist Selection
        lastJoystickMove = currentTime;
        updateScreen();
      } else if (currentScreen == 2) {
        currentScreen = 1; // Back to Track Selection
        lastJoystickMove = currentTime;
        updateScreen();
      }
    }

    // --- PUSHED UP (Y-Axis drops below 1800) ---
    else if (yVal < 1800) {
      if (currentScreen == 0) {
        selectedPlaylist = (selectedPlaylist - 1 + totalPlaylists) % totalPlaylists;
      } else if (currentScreen == 1) {
        selectedTrack = (selectedTrack - 1 + totalTracksPerPlaylist) % totalTracksPerPlaylist;
      } else if (currentScreen == 2) {
        systemVolume = min(21, systemVolume + 1);
      }
      lastJoystickMove = currentTime;
      updateScreen();
    } 
    
    // --- PULLED DOWN (Y-Axis spikes above 3600) ---
    else if (yVal > 3600) {
      if (currentScreen == 0) {
        selectedPlaylist = (selectedPlaylist + 1) % totalPlaylists;
      } else if (currentScreen == 1) {
        selectedTrack = (selectedTrack + 1) % totalTracksPerPlaylist;
      } else if (currentScreen == 2) {
        systemVolume = max(0, systemVolume - 1);
      }
      lastJoystickMove = currentTime;
      updateScreen();
    }
  }

  // 2. HANDLE SELECTION CLICKS (SWITCH Button)
  if (buttonState == LOW && lastButtonState == HIGH) {
    if (currentTime - lastButtonPress > 250) { // Debounce Check
      
      if (currentScreen == 0) {
        currentScreen = 1; // Move from Playlist view to Track view
      } 
      else if (currentScreen == 1) {
        currentScreen = 2; // Move from Track view to Playback UI
        isPlaying = true;
        trackStartTime = millis(); // Reset simulated time tracker
        simulatedElapsedSeconds = 0;
      } 
      else if (currentScreen == 2) {
        isPlaying = !isPlaying; // Simple Play/Pause toggle
        if (isPlaying) {
          // Adjust start time to resume seamlessly where paused
          trackStartTime = millis() - (simulatedElapsedSeconds * 1000);
        }
      }
      
      updateScreen();
      lastButtonPress = currentTime;
    }
  }
  lastButtonState = buttonState;
}

void updateScreen() {
  display.clearDisplay();
  display.setTextColor(SSD1306_WHITE);
  display.setTextSize(1);

  // ==========================================================
  // SCREEN 0: PLAYLIST SELECTION MENU
  // ==========================================================
  if (currentScreen == 0) {
    display.setCursor(0, 0);
    display.println("--- MY PLAYLISTS ---");
    display.drawFastHLine(0, 10, 128, SSD1306_WHITE);

    int yPos = 16;
    for (int i = 0; i < totalPlaylists; i++) {
      display.setCursor(0, yPos);
      if (i == selectedPlaylist) {
        display.print("> ");
      } else {
        display.print("  ");
      }
      display.println(playlists[i]);
      yPos += 14;
    }
  } 
  // ==========================================================
  // SCREEN 1: TRACK SELECTION MENU
  // ==========================================================
  else if (currentScreen == 1) {
    display.setCursor(0, 0);
    display.print("PLAYLIST: ");
    display.println(playlists[selectedPlaylist]);
    display.drawFastHLine(0, 10, 128, SSD1306_WHITE);

    int yPos = 16;
    for (int i = 0; i < totalTracksPerPlaylist; i++) {
      display.setCursor(0, yPos);
      if (i == selectedTrack) {
        display.print("> ");
      } else {
        display.print("  ");
      }
      display.println(tracks[selectedPlaylist][i]);
      yPos += 14;
    }
    display.setCursor(0, 56);
    display.print("<- Tilt Left for Back");
  } 
  // ==========================================================
  // SCREEN 2: NOW PLAYING + SPOTIFY-STYLE SCROLLING LYRICS
  // ==========================================================
  else if (currentScreen == 2) {
    // Header Bar
    display.setCursor(0, 0);
    display.print(isPlaying ? "[PLAYING]" : "[PAUSED]");
    
    // Dynamic Time Stamp text alignment trick
    display.setCursor(95, 0);
    if (simulatedElapsedSeconds < 10) display.print("0:0");
    else display.print("0:");
    display.print(simulatedElapsedSeconds);
    display.drawFastHLine(0, 10, 128, SSD1306_WHITE);

    // Find the currently active lyric line matching our runtime context
    int activeLyricIndex = 0;
    for (int i = 0; i < totalLyricLines; i++) {
      if (simulatedElapsedSeconds >= mockLyrics[i].timeSeconds) {
        activeLyricIndex = i;
      }
    }

    // Render 3 lines of lyrics center stage layout: Previous, Current (Highlighted), and Next
    // Line 1: Previous line (Dimmed concept/Plain Text)
    display.setCursor(0, 16);
    if (activeLyricIndex > 0) {
      display.println(mockLyrics[activeLyricIndex - 1].text);
    }

    // Line 2: CURRENT ACTIVE LYRIC LINE (Bold/Inverted Highlight Strategy)
    display.fillRect(0, 26, 128, 11, SSD1306_WHITE);
    display.setTextColor(SSD1306_BLACK); // Text turns black over the white bar area
    display.setCursor(2, 28);
    display.println(mockLyrics[activeLyricIndex].text);
    
    // Reset colors for remaining UI elements
    display.setTextColor(SSD1306_WHITE);

    // Line 3: Next incoming lyric line
    display.setCursor(0, 40);
    if (activeLyricIndex < totalLyricLines - 1) {
      display.println(mockLyrics[activeLyricIndex + 1].text);
    }

    // Footer layout showing active volume metrics
    display.drawFastHLine(0, 52, 128, SSD1306_WHITE);
    display.setCursor(0, 56);
    display.print("VOL: ");
    display.print(systemVolume);
    display.drawRect(45, 56, 45, 7, SSD1306_WHITE);
    int barWidth = map(systemVolume, 0, 21, 0, 41);
    display.fillRect(47, 58, barWidth, 3, SSD1306_WHITE);

    display.setCursor(98, 56);
    display.print("<-B");
  }

  display.display();
}