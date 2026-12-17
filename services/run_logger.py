import csv

class RunLogger:

    columns = ["k", "t_s", "distance_cm", "error_cm", "change_cm", "left_duty", "right_duty"]

    def __init__(self, path):
        self.file = open (path, "w", newline="", encoding="utf-8")
        self.writer = csv.writer(self.file)
        self.writer.writerow(self.COLUMNS)

    def log(self, k, t_s, distance_cm, error_cm, change_cm, left_duty, right_duty):
        self.writer.writerow([k, round(t_s, 3), round(distance_cm, 1),
                              round(error_cm, 1), round(change_cm, 1),
                              left_duty, right_duty])
    def close(self):
        self.file.close()