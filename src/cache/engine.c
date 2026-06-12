#include "engine.h"

#include <string.h>
#include <stdlib.h>

static VectorCache *g_cache = NULL;

int init_cache(int max_entries, int dimensions) {
    if (max_entries <= 0 || dimensions <= 0) {
        return -1;
    }

    if (g_cache != NULL) {
        free_cache();
    }

    g_cache = (VectorCache *)malloc(sizeof(VectorCache));
    if (g_cache == NULL) {
        return -1;
    }

    g_cache->entries = (CacheEntry *)calloc((size_t)max_entries, sizeof(CacheEntry));
    if (g_cache->entries == NULL) {
        free(g_cache);
        g_cache = NULL;
        return -1;
    }

    g_cache->count = 0;
    g_cache->capacity = max_entries;
    g_cache->dimensions = dimensions;
    return 0;
}

int cache_add(const float *vector, const char *sql) {
    if (g_cache == NULL || vector == NULL || sql == NULL) {
        return -1;
    }

    if (g_cache->count >= g_cache->capacity) {
        return -1;
    }

    int idx = g_cache->count;
    int dims = g_cache->dimensions;

    float *vector_copy = (float *)malloc((size_t)dims * sizeof(float));
    if (vector_copy == NULL) {
        return -1;
    }
    memcpy(vector_copy, vector, (size_t)dims * sizeof(float));

    size_t sql_len = strlen(sql);
    char *sql_copy = (char *)malloc(sql_len + 1);
    if (sql_copy == NULL) {
        free(vector_copy);
        return -1;
    }
    memcpy(sql_copy, sql, sql_len + 1);

    g_cache->entries[idx].id = idx;
    g_cache->entries[idx].vector_data = vector_copy;
    g_cache->entries[idx].sql_string = sql_copy;
    g_cache->count++;

    return idx;
}

int cache_lookup(const float *vector, float threshold, char *out_sql, int out_len, float *out_score) {
    if (g_cache == NULL || vector == NULL || out_sql == NULL || out_len <= 0 || out_score == NULL) {
        return -1;
    }

    if (g_cache->count == 0) {
        *out_score = 0.0f;
        out_sql[0] = '\0';
        return -1;
    }

    int best_idx = -1;
    float best_score = -1.0f;
    int dims = g_cache->dimensions;

    for (int i = 0; i < g_cache->count; i++) {
        float score = cosine_similarity(vector, g_cache->entries[i].vector_data, dims);
        if (score > best_score) {
            best_score = score;
            best_idx = i;
        }
    }

    *out_score = best_score;

    if (best_idx < 0 || best_score < threshold) {
        out_sql[0] = '\0';
        return -1;
    }

    const char *matched_sql = g_cache->entries[best_idx].sql_string;
    strncpy(out_sql, matched_sql, (size_t)out_len - 1);
    out_sql[out_len - 1] = '\0';

    return best_idx;
}

int cache_get_count(void) {
    if (g_cache == NULL) {
        return 0;
    }
    return g_cache->count;
}

void free_cache(void) {
    if (g_cache == NULL) {
        return;
    }

    for (int i = 0; i < g_cache->count; i++) {
        free(g_cache->entries[i].vector_data);
        g_cache->entries[i].vector_data = NULL;
        free(g_cache->entries[i].sql_string);
        g_cache->entries[i].sql_string = NULL;
    }

    free(g_cache->entries);
    g_cache->entries = NULL;
    free(g_cache);
    g_cache = NULL;
}
