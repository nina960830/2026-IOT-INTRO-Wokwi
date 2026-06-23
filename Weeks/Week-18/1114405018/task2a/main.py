from machine import Pin, I2C, ADC
import ssd1306
import dht
import time
import network
import ujson
from umqtt.simple import MQTTClient

i2c = I2C(0, scl=Pin(22), sda=Pin(21))
oled = ssd1306.SSD1306_I2C(128, 64, i2c)

dht22 = dht.DHT22(Pin(27))

gas_adc = ADC(Pin(35))
gas_adc.atten(ADC.ATTN_11DB)

K = 2.60
P = 2.467

def raw_to_ppm(raw):
    v = raw / 4095.0
    if v >= 1.0:
        v = 0.999
    if v <= 0.0:
        return 0
    ratio = v / (1.0 - v)
    return int(K * (ratio ** P))

WIFI_SSID = "Wokwi-GUEST"
WIFI_PASS = ""
ACCESS_TOKEN = "49v28p1lsxd5c5yj8bdx"
MQTT_PASS = "ma4u6cwatn9ldqnkln5d"
TB_HOST = "mqtt.thingsboard.cloud"
SEND_INTERVAL = 5
THRESHOLD = 130
MQTT_RETRY_INTERVAL_MS = 10000

wlan = network.WLAN(network.STA_IF)
wlan.active(True)
wlan.connect(WIFI_SSID, WIFI_PASS)

def connect_mqtt():
    if not wlan.isconnected():
        return None
    client = MQTTClient(
        client_id=b"oyz92w9jtw5uq3riz4tr",
        server=TB_HOST,
        port=1883,
        user=ACCESS_TOKEN,
        password=MQTT_PASS
    )
    client.connect()
    print("[MQTT] Connected")
    return client

mqtt_client = None
last_mqtt_retry_ms = 0

last_publish_ms = 0

while True:
    try:
        if wlan.isconnected():
            print("[WiFi] OK", wlan.ifconfig())
        else:
            print("[WiFi] Connecting...")

        dht22.measure()
        t = dht22.temperature()
        h = dht22.humidity()
        raw = gas_adc.read()
        ppm = raw_to_ppm(raw)

        print("[DEBUG] t={:.1f}C h={:.1f}% DATA={} MQ2={}".format(t, h, raw, ppm))
        if ppm > THRESHOLD:
            print("[ALARM] Gas ppm {} > {}".format(ppm, THRESHOLD))

        oled.fill(0)
        oled.text("Dacheng AirMon", 8, 0)
        oled.text("Temp:{:.1f}C".format(t), 8, 20)
        oled.text("Humi:{:.1f}%".format(h), 8, 32)
        oled.text("GAS: {}ppm".format(ppm), 8, 44)
        oled.show()

        now = time.ticks_ms()
        if mqtt_client is None and time.ticks_diff(now, last_mqtt_retry_ms) >= MQTT_RETRY_INTERVAL_MS:
            last_mqtt_retry_ms = now
            try:
                mqtt_client = connect_mqtt()
            except Exception as e:
                print("[MQTT] Connect failed:", e)

        if now - last_publish_ms >= SEND_INTERVAL * 1000:
            last_publish_ms = now
            if mqtt_client is not None:
                try:
                    telemetry = ujson.dumps({"gas_ppm": ppm})
                    mqtt_client.publish(b"v1/devices/me/telemetry", telemetry)
                    print("[MQTT] Published:", telemetry)
                except Exception as e:
                    print("[MQTT] Publish failed:", e)
                    mqtt_client = None

        time.sleep(2)

    except Exception as e:
        print("[ERROR]", e)
        time.sleep(2)