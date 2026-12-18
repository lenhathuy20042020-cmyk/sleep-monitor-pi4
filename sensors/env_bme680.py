class EnvBME680:
    """Driver đọc nhiệt độ, độ ẩm, áp suất và điện trở khí VOC từ BME680 qua I2C."""

    def __init__(self, i2c_addr: int = 0x77, temp_offset: float = -2.0):
        import bme680

        self.bme680 = bme680
        try:
            self.sensor = bme680.BME680(i2c_addr)
        except (RuntimeError, IOError):
            fallback = 0x76 if i2c_addr == 0x77 else 0x77
            self.sensor = bme680.BME680(fallback)

        self.sensor.set_humidity_oversample(bme680.OS_2X)
        self.sensor.set_pressure_oversample(bme680.OS_4X)
        self.sensor.set_temperature_oversample(bme680.OS_8X)
        self.sensor.set_filter(bme680.FILTER_SIZE_3)
        self.sensor.set_temp_offset(temp_offset)

        self.sensor.set_gas_status(bme680.ENABLE_GAS_MEAS)
        self.sensor.set_gas_heater_temperature(320)
        self.sensor.set_gas_heater_duration(150)
        self.sensor.select_gas_heater_profile(0)

        self._last = {"temp": 25.0, "hum": 55.0, "press": 1013.0, "voc": 150000.0}

    def read_env(self) -> dict:
        if self.sensor.get_sensor_data():
            d = self.sensor.data
            voc = float(d.gas_resistance) if d.heat_stable else self._last["voc"]
            self._last = {
                "temp": round(float(d.temperature), 1),
                "hum": round(float(d.humidity), 1),
                "press": round(float(d.pressure), 1),
                "voc": round(voc, 0),
            }
        return dict(self._last)

    def close(self):
        pass
