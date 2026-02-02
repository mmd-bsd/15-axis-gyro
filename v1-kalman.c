#include <math.h>

#define RAD_TO_DEG (180.0f / M_PI)
#define DT 0.01f // Sampling time (100 Hz)
#define GRAVITY 9.81f // Gravity in m/s^2

// Sensor data structs
typedef struct {
    float x, y, z;
} SensorData_t;

// Kalman filter struct
typedef struct {
    float angle; // Estimated angle
    float bias;  // Gyro bias
    float P[2][2]; // Error covariance matrix
    float Q_angle; // Process noise variance
    float Q_bias;  // Bias noise variance
    float R_measure; // Measurement noise variance
} Kalman_t;

// Calibration parameters for magnetometer
typedef struct {
    float bx, by, bz; // Hard Iron offsets
    float sx, sy, sz; // Soft Iron scaling factors
} MagCalibration_t;

// Output struct for angles
typedef struct {
    float roll, pitch, yaw;
} Angles_t;

// Global calibration parameters (should be set from prior calibration)
MagCalibration_t magCalib = {
    .bx = 0.0f, .by = 0.0f, .bz = 0.0f, // Replace with actual Hard Iron offsets
    .sx = 1.0f, .sy = 1.0f, .sz = 1.0f  // Replace with actual Soft Iron scales
};

// Kalman filter instances
Kalman_t kalmanRoll = {0};
Kalman_t kalmanPitch = {0};
Kalman_t kalmanYaw = {0};

// Initialize Kalman filter
void Kalman_Init(Kalman_t *kalman) {
    kalman->angle = 0.0f;
    kalman->bias = 0.0f;
    kalman->Q_angle = 0.001f; // Tune based on gyro noise
    kalman->Q_bias = 0.003f;  // Tune based on gyro drift
    kalman->R_measure = 0.03f; // Tune based on accel/mag noise
    kalman->P[0][0] = 0.0f;
    kalman->P[0][1] = 0.0f;
    kalman->P[1][0] = 0.0f;
    kalman->P[1][1] = 0.0f;
}

// Kalman filter update
float Kalman_Update(Kalman_t *kalman, float newAngle, float newRate) {
    // Predict
    float rate = newRate - kalman->bias;
    kalman->angle += DT * rate;
    
    kalman->P[0][0] += DT * (DT * kalman->P[1][1] - kalman->P[0][1] - kalman->P[1][0] + kalman->Q_angle);
    kalman->P[0][1] -= DT * kalman->P[1][1];
    kalman->P[1][0] -= DT * kalman->P[1][1];
    kalman->P[1][1] += kalman->Q_bias * DT;
    
    // Update
    float S = kalman->P[0][0] + kalman->R_measure;
    float K[2];
    K[0] = kalman->P[0][0] / S;
    K[1] = kalman->P[1][0] / S;
    
    float y = newAngle - kalman->angle;
    kalman->angle += K[0] * y;
    kalman->bias += K[1] * y;
    
    float P00_temp = kalman->P[0][0];
    float P01_temp = kalman->P[0][1];
    kalman->P[0][0] -= K[0] * P00_temp;
    kalman->P[0][1] -= K[0] * P01_temp;
    kalman->P[1][0] -= K[1] * P00_temp;
    kalman->P[1][1] -= K[1] * P01_temp;
    
    return kalman->angle;
}

// Apply magnetometer calibration
void Apply_Magnetometer_Calibration(SensorData_t *mag_raw, SensorData_t *mag_calib, MagCalibration_t *calib) {
    mag_calib->x = (mag_raw->x - calib->bx) * calib->sx;
    mag_calib->y = (mag_raw->y - calib->by) * calib->sy;
    mag_calib->z = (mag_raw->z - calib->bz) * calib->sz;
}

// Main sensor fusion function
void SensorFusion(SensorData_t *accel1, SensorData_t *accel2, SensorData_t *gyro1, SensorData_t *gyro2, SensorData_t *mag, Angles_t *angles) {
    static int is_initialized = 0;
    if (!is_initialized) {
        Kalman_Init(&kalmanRoll);
        Kalman_Init(&kalmanPitch);
        Kalman_Init(&kalmanYaw);
        is_initialized = 1;
    }
    
    // Combine accelerometers and gyroscopes using weighted averaging
    float sigma_a1 = 0.05f, sigma_a2 = 0.05f; // Noise variance for accelerometers (tune based on datasheet)
    float sigma_g1 = 0.1f, sigma_g2 = 0.1f;  // Noise variance for gyroscopes (tune based on datasheet)
    
    float w_a1 = sigma_a2 * sigma_a2 / (sigma_a1 * sigma_a1 + sigma_a2 * sigma_a2);
    float w_a2 = sigma_a1 * sigma_a1 / (sigma_a1 * sigma_a1 + sigma_a2 * sigma_a2);
    float w_g1 = sigma_g2 * sigma_g2 / (sigma_g1 * sigma_g1 + sigma_g2 * sigma_g2);
    float w_g2 = sigma_g1 * sigma_g1 / (sigma_g1 * sigma_g1 + sigma_g2 * sigma_g2);
    
    SensorData_t accel_combined, gyro_combined;
    accel_combined.x = w_a1 * accel1->x + w_a2 * accel2->x;
    accel_combined.y = w_a1 * accel1->y + w_a2 * accel2->y;
    accel_combined.z = w_a1 * accel1->z + w_a2 * accel2->z;
    gyro_combined.x = w_g1 * gyro1->x + w_g2 * gyro2->x;
    gyro_combined.y = w_g1 * gyro1->y + w_g2 * gyro2->y;
    gyro_combined.z = w_g1 * gyro1->z + w_g2 * gyro2->z;
    
    // Apply magnetometer calibration
    SensorData_t mag_calib;
    Apply_Magnetometer_Calibration(mag, &mag_calib, &magCalib);
    
    // Calculate initial roll and pitch from accelerometer
    float roll_acc = atan2(accel_combined.y, accel_combined.z) * RAD_TO_DEG;
    float pitch_acc = atan2(-accel_combined.x, sqrt(accel_combined.y * accel_combined.y + accel_combined.z * accel_combined.z)) * RAD_TO_DEG;
    
    // Calculate yaw from magnetometer, corrected for roll and pitch
    float cosPitch = cos(pitch_acc / RAD_TO_DEG);
    float sinPitch = sin(pitch_acc / RAD_TO_DEG);
    float cosRoll = cos(roll_acc / RAD_TO_DEG);
    float sinRoll = sin(roll_acc / RAD_TO_DEG);
    
    float mag_x = mag_calib.x * cosPitch + mag_calib.z * sinPitch;
    float mag_y = mag_calib.x * sinRoll * sinPitch + mag_calib.y * cosRoll - mag_calib.z * sinRoll * cosPitch;
    float yaw_mag = atan2(-mag_y, mag_x) * RAD_TO_DEG;
    
    // Apply Kalman filter
    angles->roll = Kalman_Update(&kalmanRoll, roll_acc, gyro_combined.x);
    angles->pitch = Kalman_Update(&kalmanPitch, pitch_acc, gyro_combined.y);
    angles->yaw = Kalman_Update(&kalmanYaw, yaw_mag, gyro_combined.z);
}

int main(void) {
    HAL_Init();
    // Other initializations (clock, UART, sensors, etc.)
    
    // Declare sensor data structs
    SensorData_t accel1, accel2, gyro1, gyro2, mag;
    Angles_t angles; // Declare angles struct to store roll, pitch, yaw
    
    while (1) {
        // Read sensor data into accel1, accel2, gyro1, gyro2, mag
        // (Assume these are populated via I2C/SPI reads)
        SensorFusion(&accel1, &accel2, &gyro1, &gyro2, &mag, &angles);
        
        // Use angles.roll, angles.pitch, angles.yaw (e.g., send to UART)
        char buffer[100];
        sprintf(buffer, "Roll: %.2f, Pitch: %.2f, Yaw: %.2f\r\n", 
                angles.roll, angles.pitch, angles.yaw);
        HAL_UART_Transmit(&huart2, (uint8_t*)buffer, strlen(buffer), 100);
        
        HAL_Delay(10); // 100 Hz
    }
}