#include "engine.h"

#include <math.h>

float dot_product(const float *a, const float *b, int n) {
    float sum = 0.0f;
    for (int i = 0; i < n; i++) {
        sum += a[i] * b[i];
    }
    return sum;
}

float vector_magnitude(const float *v, int n) {
    return sqrtf(dot_product(v, v, n));
}

float cosine_similarity(const float *a, const float *b, int n) {
    float mag_a = vector_magnitude(a, n);
    float mag_b = vector_magnitude(b, n);

    if (mag_a == 0.0f || mag_b == 0.0f) {
        return 0.0f;
    }

    return dot_product(a, b, n) / (mag_a * mag_b);
}
