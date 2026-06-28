// =============================================================================
// AHNS — Adaptive Hybrid Navigation System (EKF-TRN) — C++ reference
// -----------------------------------------------------------------------------
// Самодостаточная иллюстративная реализация ядра алгоритма гибридной
// навигации БПЛА без GNSS: инерциальное счисление (predict) + коррекция по
// рельефу (gradient TRN) с классификацией местности по локальной шероховатости.
//
// ВНИМАНИЕ: это СПРАВОЧНЫЙ пример для документации. Боевая система живёт на
// Python (services/app/app/modules/navigation) поверх NumPy/SciPy/rasterio.
// Здесь намеренно упрощён вектор состояния (6D: позиция + скорость) — полная
// система оценивает 17 параметров (включая кватернион ориентации и смещения
// нуля датчиков). Цель файла — показать, КАК тот же алгоритм выглядит на C++:
// ручное управление матрицами, типами и памятью против лаконичного NumPy.
//
// Сборка:  g++ -O3 -march=native -std=c++17 -o ahns ahns_reference.cpp
// Запуск:  ./ahns
// =============================================================================

#include <array>
#include <cmath>
#include <cstdio>
#include <vector>

// ---------- Мини-линал на фиксированных размерах (то, что в Python даёт NumPy)
template <int N>
using Vec = std::array<double, N>;

template <int R, int C>
using Mat = std::array<std::array<double, C>, R>;

// Цифровая карта рельефа
struct Dem {
    int rows, cols;
    double res_m;                 // размер пикселя в метрах
    std::vector<double> h;        // высоты, row-major

    double at(int r, int c) const {
        r = std::max(0, std::min(rows - 1, r));
        c = std::max(0, std::min(cols - 1, c));
        return h[r * cols + c];
    }

    // Билинейная интерполяция высоты
    double height(double r, double c) const {
        r = std::max(0.0, std::min(double(rows - 1), r));
        c = std::max(0.0, std::min(double(cols - 1), c));
        int r0 = int(std::floor(r)), c0 = int(std::floor(c));
        int r1 = std::min(r0 + 1, rows - 1), c1 = std::min(c0 + 1, cols - 1);
        double fr = r - r0, fc = c - c0;
        double top = at(r0, c0) * (1 - fc) + at(r0, c1) * fc;
        double bot = at(r1, c0) * (1 - fc) + at(r1, c1) * fc;
        return top * (1 - fr) + bot * fr;
    }

    // Локальная шероховатость рельефа (sigma_dem) в окне W x W
    double local_std(int r, int c, int win = 7) const {
        double sum = 0, sum2 = 0;
        int n = 0, k = win / 2;
        for (int dr = -k; dr <= k; ++dr)
            for (int dc = -k; dc <= k; ++dc) {
                double v = at(r + dr, c + dc);
                sum += v;
                sum2 += v * v;
                ++n;
            }
        double mean = sum / n;
        return std::sqrt(std::max(0.0, sum2 / n - mean * mean));
    }
};

enum class Terrain { Flat, Moderate, Rugged };

// Классификация рельефа по sigma_dem
static Terrain classify(double sigma_dem) {
    if (sigma_dem < 20.0) return Terrain::Flat;
    if (sigma_dem <= 100.0) return Terrain::Moderate;
    return Terrain::Rugged;
}

// =============================================================================
// Расширенный фильтр Калмана (упрощённый, 6 состояний: x y z vx vy vz)
// =============================================================================
class AhnsEkf {
public:
    static constexpr int N = 6;

    AhnsEkf(const Dem& dem) : dem_(dem) {
        x_.fill(0.0);
        for (int i = 0; i < N; ++i)
            for (int j = 0; j < N; ++j) P_[i][j] = (i == j) ? 50.0 : 0.0;
    }

    void set_state(double r, double c, double z) { x_ = {r, c, z, 0, 0, 0}; }
    void set_velocity(double vr, double vc, double vz) { x_[3] = vr; x_[4] = vc; x_[5] = vz; }
    const Vec<N>& state() const { return x_; }

    // Этап предсказания (инерциальное счисление по ускорению)
    void predict(double ax, double ay, double az, double dt) {
        x_[0] += x_[3] * dt + 0.5 * ax * dt * dt;
        x_[1] += x_[4] * dt + 0.5 * ay * dt * dt;
        x_[2] += x_[5] * dt + 0.5 * az * dt * dt;
        x_[3] += ax * dt;
        x_[4] += ay * dt;
        x_[5] += az * dt;

        Mat<N, N> F{};
        for (int i = 0; i < N; ++i) F[i][i] = 1.0;
        F[0][3] = F[1][4] = F[2][5] = dt;

        Mat<N, N> FP{};
        for (int i = 0; i < N; ++i)
            for (int j = 0; j < N; ++j) {
                double s = 0;
                for (int k = 0; k < N; ++k) s += F[i][k] * P_[k][j];
                FP[i][j] = s;
            }
        for (int i = 0; i < N; ++i)
            for (int j = 0; j < N; ++j) {
                double s = 0;
                for (int k = 0; k < N; ++k) s += FP[i][k] * F[j][k];
                P_[i][j] = s + (i == j ? q_proc_ : 0.0);
            }
    }

    // Коррекция по рельефу (gradient TRN) — основной режим
    void update_trn(double clearance_meas, double sensor_var) {
        double r = x_[0], c = x_[1], zalt = x_[2];
        double sigma = dem_.local_std(int(std::round(r)), int(std::round(c)));
        Terrain cls = classify(sigma);
        if (cls == Terrain::Flat) return;  // градиент ~0, горизонталь не правим

        double h_map = dem_.height(r, c);
        double pred = zalt - h_map;        // предсказанный клиренс
        double dz = clearance_meas - pred; // невязка

        double d = 1.0;                    // шаг конечных разностей (пиксель)
        double gx = (dem_.height(r + d, c) - dem_.height(r - d, c)) / (2 * d);
        double gy = (dem_.height(r, c + d) - dem_.height(r, c - d)) / (2 * d);

        // Адаптивный шум: круче склон -> сильнее коррекция
        double grad2 = gx * gx + gy * gy;
        double R = (sensor_var + sigma * sigma) / (grad2 + 1e-3);

        // H = [-dh/dx -dh/dy 1 0 0 0]  (клиренс через рельеф и высоту)
        Vec<N> H{-gx, -gy, 1.0, 0, 0, 0};

        // S = H P H^T + R ; K = P H^T / S
        Vec<N> PHt{};
        for (int i = 0; i < N; ++i) {
            double s = 0;
            for (int j = 0; j < N; ++j) s += P_[i][j] * H[j];
            PHt[i] = s;
        }
        double S = R;
        for (int j = 0; j < N; ++j) S += H[j] * PHt[j];
        Vec<N> K{};
        for (int i = 0; i < N; ++i) K[i] = PHt[i] / S;

        for (int i = 0; i < N; ++i) x_[i] += K[i] * dz;
        for (int i = 0; i < N; ++i)
            for (int j = 0; j < N; ++j) P_[i][j] -= K[i] * PHt[j];
    }

private:
    const Dem& dem_;
    Vec<N> x_{};
    Mat<N, N> P_{};
    double q_proc_ = 0.01;
};

// ---------- Демонстрация
static Dem make_demo_dem(int n = 256) {
    Dem dem{n, n, 30.0, std::vector<double>(size_t(n) * n)};
    for (int r = 0; r < n; ++r)
        for (int c = 0; c < n; ++c)
            dem.h[r * n + c] = std::sin(r * 0.13) * std::cos(c * 0.11) * 140.0
                             + std::sin((r + c) * 0.05) * 70.0;
    return dem;
}

int main() {
    Dem dem = make_demo_dem();
    AhnsEkf ekf(dem);

    double true_r = 70.0, true_c = 70.0, alt = 400.0;
    const double dt = 0.25, vr = 4.0, vc = 1.6;     // истинная скорость, px/c

    ekf.set_state(true_r + 9.0, true_c - 7.0, alt);  // старт с ошибкой позиции
    ekf.set_velocity(vr, vc, 0.0);                   // INS знает скорость

    for (int step = 0; step < 80; ++step) {
        true_r += vr * dt;
        true_c += vc * dt;
        ekf.predict(0.0, 0.0, 0.0, dt);              // счисление без коррекции
        double clearance = alt - dem.height(true_r, true_c);  // радиовысотомер
        ekf.update_trn(clearance, /*sensor_var=*/4.0);

        if (step % 20 == 0 || step == 79) {
            const auto& s = ekf.state();
            double err = std::hypot(s[0] - true_r, s[1] - true_c);
            std::printf("t=%5.1fs  est=(%6.1f,%6.1f)  true=(%6.1f,%6.1f)  err=%.2f px\n",
                        step * dt, s[0], s[1], true_r, true_c, err);
        }
    }
    return 0;
}
