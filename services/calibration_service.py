class CalibrationService:
    def __init__(self, repository): self.repository = repository
    def all(self): return self.repository.all()
    def add_point(self, point): return self.repository.add(point)
    def duty_for(self, speed_m_s):
        points = sorted(self.all(), key=lambda p: p.speed)
        if not points: raise ValueError('Таблица калибровки пуста')
        if speed_m_s < points[0].speed or speed_m_s > points[-1].speed:
            raise ValueError('Запрошенная скорость находится вне диапазона калибровки')
        if speed_m_s == points[0].speed: return points[0].duty_percent
        if speed_m_s == points[-1].speed: return points[-1].duty_percent
        for left, right in zip(points, points[1:]):
            if left.speed <= speed_m_s <= right.speed:
                if right.speed == left.speed: return max(left.duty_percent, right.duty_percent)
                ratio = (speed_m_s-left.speed)/(right.speed-left.speed)
                return left.duty_percent + ratio*(right.duty_percent-left.duty_percent)
        raise ValueError('Не удалось интерполировать калибровку')
