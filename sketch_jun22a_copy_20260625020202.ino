?#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include "Audio.h"
#include "FS.h"
#include "SD.h"


// OLED Screen Setup (Moved SCL to 14)
#define SCREEN_WIDTH 128
#define SCREEN_HEIGHT 64
#define OLED_SDA 21
#define OLED_SCL 14
Adafruit_SSD1306 display(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, -1);


// Your Custom Pin Definitions
#define BTN_PLAY_PAUSE 4
#define BTN_PREV       5
#define BTN_NEXT       15
#define SD_CS          33


// Digital Audio DAC Pins
#define I2S_LRC        25
#define I2S_BCLK       26
#define I2S_DOUT       22


Audio audio;


// Playlist Configuration
const char* playlist[] = {
  "/track1.mp3",
  "/track2.mp3",
  "/track3.mp3"
};
int currentTrack = 0;
int totalTracks = 3;
bool isPlaying = false;


bool lastPlayState = HIGH;
bool lastNextState = HIGH;
bool lastPrevState = HIGH;


void setup() {
  Serial.begin(115200);
  delay(1000); // Give the serial monitor a second to open
  Serial.println("--- SYSTEM BOOTING ---");
  // Initialize custom I2C for the OLED on pins 21 and 14
  Wire.begin(OLED_SDA, OLED_SCL);
  if(!display.begin(SSD1306_SWITCHCAPVCC, 0x3C)) {
    Serial.println("OLED failed");
    // Change for(;;); to return; so it doesn't freeze the system
    return;
  }


  // Buttons Setup
  pinMode(BTN_PLAY_PAUSE, INPUT_PULLUP);
  pinMode(BTN_PREV, INPUT_PULLUP);
  pinMode(BTN_NEXT, INPUT_PULLUP);


  // Initialize MicroSD Card
  pinMode(SD_CS, OUTPUT);
  // Initialize MicroSD Card
if(!SD.begin(SD_CS)){
    Serial.println("SD FAILED");
    return;
}

Serial.println("SD OK");

File root = SD.open("/");

while(true){
    File file = root.openNextFile();
    if(!file) break;

    Serial.print("FILE: ");
    Serial.println(file.name());
}


  // Configure Audio Output to DAC
  audio.setPinout(I2S_BCLK, I2S_LRC, I2S_DOUT);
  audio.setVolume(12); // Volume level (0 to 21)


  // Start playing the first track automatically
  audio.connecttoFS(SD, playlist[currentTrack]);
  isPlaying = true;
  updateScreen();
}


void loop() {
  audio.loop(); // Essential function: Keeps streaming audio data to the DAC


  // Read button states
  bool playState = digitalRead(BTN_PLAY_PAUSE);
  bool nextState = digitalRead(BTN_NEXT);
  bool prevState = digitalRead(BTN_PREV);


// Play/Pause Action
  if (playState == LOW && lastPlayState == HIGH) {
    audio.pauseResume(); // <--- Updated to the correct function name
    isPlaying = !isPlaying;
    updateScreen();
   // delay(150);
  }
 
  // Next Track Action
  if (nextState == LOW && lastNextState == HIGH) {
    currentTrack = (currentTrack + 1) % totalTracks;
    audio.connecttoFS(SD, playlist[currentTrack]);
    isPlaying = true;
    updateScreen();
  //  delay(150);
  }


  // Previous Track Action
  if (prevState == LOW && lastPrevState == HIGH) {
    currentTrack = (currentTrack - 1 + totalTracks) % totalTracks;
    audio.connecttoFS(SD, playlist[currentTrack]);
    isPlaying = true;
    updateScreen();
   // delay(150);
  }


  lastPlayState = playState;
  lastNextState = nextState;
  lastPrevState = prevState;
}


void updateScreen() {
  display.clearDisplay();
  display.setTextColor(SSD1306_WHITE);        
 
  display.setTextSize(1);
  display.setCursor(0, 0);            
  display.println("--- ESP32 AUDIO ---");
 
  display.setCursor(0, 22);
  if (isPlaying) {
    display.println(">> PLAYING:");
  } else {
    display.println("|| PAUSED:");
  }
 
  display.setCursor(0, 40);
  // Strips the "/" from the display filename
  display.println(playlist[currentTrack] + 1);
 
  display.display();
}
