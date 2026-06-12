#ifndef PROMPTSQL_CACHE_ENGINE_H
#define PROMPTSQL_CACHE_ENGINE_H

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
    int id;
    float *vector_data;
    char *sql_string;
} CacheEntry;

typedef struct {
    CacheEntry *entries;
    int count;
    int capacity;
    int dimensions;
} VectorCache;

float dot_product(const float *a, const float *b, int n);
float vector_magnitude(const float *v, int n);
float cosine_similarity(const float *a, const float *b, int n);

int init_cache(int max_entries, int dimensions);
int cache_add(const float *vector, const char *sql);
int cache_lookup(const float *vector, float threshold, char *out_sql, int out_len, float *out_score);
int cache_get_count(void);
void free_cache(void);

#ifdef __cplusplus
}
#endif

#endif
