# 🚦 G.A.N.D.A.L.F. 
**G**eospatial **A**I **N**etwork for **D**etection, **A**lerting, **L**ane **F**reedom

G.A.N.D.A.L.F. is a smart traffic analysis dashboard that uses real-time computer vision and generative AI to manage intersections, detect pedestrians and emergency vehicles, and seamlessly control traffic hardware dynamically.

Built for **PickHacks**.

## ✨ Key Features
* **Real-Time Vision Analysis:** Uses a live camera feed (via `streamlit-webrtc`) and Google's Gemini AI to monitor intersections, calculate traffic density, and detect pedestrians, buses, ambulances, and police vehicles in real-time.
* **IoT Hardware Integration:** Bi-directional communication with an Arduino module. It reads PIR motion sensors to detect waiting pedestrians and outputs WALK/STOP signals to physical traffic lights.
* **Smart Audio Alerts:** Uses ElevenLabs AI to dynamically generate and broadcast voice alerts (e.g., "Pedestrians on road, please wait" or "Ambulance approaching, do not cross").
* **Live Interactive Map:** Top-down, dynamically mapping dashboard built with Matplotlib and Streamlit, showing lane occupancy and current light states.

## 🛠️ Tech Stack
* **Frontend/Dashboard:** Python, [Streamlit](https://streamlit.io/), OpenCV, Matplotlib
* **AI & Machine Learning:** [Google Gemini API](https://deepmind.google/technologies/gemini/)
* **Voice Generation:** [ElevenLabs API](https://elevenlabs.io/) & `sounddevice`
* **Hardware:** Arduino Uno, PIR Motion Sensors, PySerial

## ⚙️ Setup & Installation


```bash
git clone https://github.com/YourUsername/Gandalf.git
cd Gandalf/Pickhacks/smart-traffic-analyzer

pip install numpy matplotlib streamlit streamlit-webrtc streamlit-autorefresh opencv-python av google-genai python-dotenv sounddevice elevenlabs pyserial

GEMINI_API_KEY=your_gemini_api_key_here
ELEVENLABS_API_KEY=your_elevenlabs_api_key_here

## Hardware Setup (Arduino)
Open the arduino/traffic_controller/traffic_controller.ino file in the Arduino IDE.
Flash the code to your Arduino board.
Ensure your PIR sensor and LED signal lights are wired to the correct pins as specified in the .ino file.
Plug the Arduino into your computer via USB. The Streamlit app's sidebar will let you select the COM port to connect to it.

## Run the Application
Start the Streamlit development server:
streamlit run app.py

👥 Team
[Astitva Swaroop]
[Symere Mung]
[Stephanie A]