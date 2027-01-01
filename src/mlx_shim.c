// A thin C shim over mlx-c for the Blood probe. It has generic array operations only; the model is written in Blood.
//
// Blood holds arrays as u64 handles, which are the ctx pointers of mlx_array. Every array that a call returns is put on a list,
// and mp_release frees those made since a mark, so that Blood does not free each intermediate result. mp_keep takes one off the list.
//
// Errors are sticky: the first message of MLX is kept, a failed call returns 0, and mp_eval and mp_read report it.
// mp_error hands the message over and forgets it, so that work can go on. An array of a failed call stays unusable.
#include <mlx/c/mlx.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static char err[2048];
static mlx_stream gpu;
static uint64_t *pool;
static size_t used, room;

static void on_error(const char *msg, void *data) { (void)data; if (!err[0]) strlcpy(err, msg && msg[0] ? msg : "unknown MLX error", sizeof err); }
static mlx_array at(uint64_t h) { return (mlx_array){.ctx = (void *)(uintptr_t)h}; }
static uint64_t put(int rc, mlx_array a) {
    if (rc || err[0] || !a.ctx) { on_error("an MLX call failed without a message", NULL); mlx_array_free(a); return 0; }
    if (used == room) {
        room = room ? room * 2 : 4096;
        pool = realloc(pool, room * sizeof *pool);
        if (!pool) abort();
    }
    return pool[used++] = (uint64_t)(uintptr_t)a.ctx;
}
#define RET(call) do { mlx_array r = mlx_array_new(); int rc = (call); return put(rc, r); } while (0)
#define BAD(what) do { on_error(what, NULL); return 0; } while (0)
static const mlx_optional_int none_int = {0, false};

// The message, which is forgotten with this call.
size_t mp_error(uint8_t *buf, size_t len) {
    size_t n = strlen(err);
    if (n > len) n = len;
    memcpy(buf, err, n);
    err[0] = 0;
    return n;
}

// Uses the GPU, and fails when there is none.
int32_t mp_open(void) {
    mlx_set_error_handler(on_error, NULL, NULL);
    bool ok = false;
    if (mlx_metal_is_available(&ok) || !ok) { on_error("MLX has no Metal device", NULL); return -1; }
    mlx_device d = mlx_device_new_type(MLX_GPU, 0);
    int rc = mlx_set_default_device(d);
    mlx_device_free(d);
    gpu = mlx_default_gpu_stream_new();
    // Lets MLX keep the weights resident. A measurement with and without it showed no clear difference.
    size_t old;
    mlx_set_wired_limit(&old, (size_t)40 << 30);
    return rc || err[0] ? -1 : 0;
}
// The device of the stream that every operation runs on.
size_t mp_device(uint8_t *buf, size_t len) {
    mlx_device d = mlx_device_new();
    mlx_string s = mlx_string_new();
    size_t n = 0;
    if (!mlx_stream_get_device(&d, gpu) && !mlx_device_tostring(&s, d)) {
        n = strlen(mlx_string_data(s));
        if (n > len) n = len;
        memcpy(buf, mlx_string_data(s), n);
    }
    mlx_string_free(s);
    mlx_device_free(d);
    return n;
}
size_t mp_version(uint8_t *buf, size_t len) {
    mlx_string s = mlx_string_new();
    size_t n = 0;
    if (!mlx_version(&s)) {
        n = strlen(mlx_string_data(s));
        if (n > len) n = len;
        memcpy(buf, mlx_string_data(s), n);
    }
    mlx_string_free(s);
    return n;
}
// 0 active, 1 peak, 2 cached bytes.
uint64_t mp_memory(uint32_t what) {
    size_t n = 0;
    if (what == 0) mlx_get_active_memory(&n); else if (what == 1) mlx_get_peak_memory(&n); else mlx_get_cache_memory(&n);
    return n;
}
void mp_cache_limit(uint64_t bytes) { size_t old; mlx_set_cache_limit(&old, bytes); }

uint64_t mp_mark(void) { return used; }
void mp_release(uint64_t mark) { while (used > mark) mlx_array_free(at(pool[--used])); }
// Frees the arrays since a mark, except the live ones, which keep their handles. MLX can reuse the buffer of an intermediate result
// during an evaluation only when nobody else holds the array, so a long graph needs this while it is built.
void mp_sweep(uint64_t mark, const uint64_t *live, size_t n) {
    size_t to = mark;
    for (size_t i = mark; i < used; i++) {
        bool found = false;
        for (size_t j = 0; j < n && !found; j++) found = live[j] == pool[i];
        if (found) pool[to++] = pool[i]; else mlx_array_free(at(pool[i]));
    }
    used = to;
}
uint64_t mp_keep(uint64_t a) {
    mlx_array r = mlx_array_new();
    if (mlx_array_set(&r, at(a))) { mlx_array_free(r); return 0; }
    return (uint64_t)(uintptr_t)r.ctx;
}
void mp_free(uint64_t a) { if (a) mlx_array_free(at(a)); }

uint64_t mp_new(const uint8_t *data, size_t len, const int32_t *shape, size_t dims, uint32_t dtype) {
    size_t n = mlx_dtype_size((mlx_dtype)dtype);
    for (size_t i = 0; i < dims; i++) n *= (size_t)shape[i];
    if (n != len) BAD("mp_new: the bytes do not fit the shape");
    return put(0, mlx_array_new_data(data, shape, (int)dims, (mlx_dtype)dtype));
}
uint64_t mp_scalar(float x, uint32_t dtype) {
    mlx_array f = mlx_array_new_float32(x), r = mlx_array_new();
    int rc = mlx_astype(&r, f, (mlx_dtype)dtype, gpu);
    mlx_array_free(f);
    return put(rc, r);
}
uint64_t mp_arange(int32_t start, int32_t stop, uint32_t dtype) { RET(mlx_arange(&r, start, stop, 1, (mlx_dtype)dtype, gpu)); }
uint64_t mp_zeros(const int32_t *shape, size_t dims, uint32_t dtype) { RET(mlx_zeros(&r, shape, dims, (mlx_dtype)dtype, gpu)); }

uint64_t mp_unary(uint32_t op, uint64_t a) {
    typedef int (*fn)(mlx_array *, const mlx_array, const mlx_stream);
    static const fn f[] = {mlx_abs, mlx_exp, mlx_log, mlx_log1p, mlx_tanh, mlx_sigmoid, mlx_sqrt, mlx_rsqrt, mlx_negative, mlx_square, mlx_to_fp8};
    if (op >= sizeof f / sizeof f[0]) BAD("mp_unary: unknown operation");
    RET(f[op](&r, at(a), gpu));
}
uint64_t mp_binary(uint32_t op, uint64_t a, uint64_t b) {
    typedef int (*fn)(mlx_array *, const mlx_array, const mlx_array, const mlx_stream);
    static const fn f[] = {mlx_add, mlx_subtract, mlx_multiply, mlx_divide, mlx_matmul, mlx_maximum, mlx_minimum, mlx_less, mlx_less_equal,
                           mlx_equal, mlx_logical_and, mlx_bitwise_and, mlx_bitwise_or, mlx_left_shift, mlx_right_shift};
    if (op >= sizeof f / sizeof f[0]) BAD("mp_binary: unknown operation");
    RET(f[op](&r, at(a), at(b), gpu));
}
uint64_t mp_axis(uint32_t op, uint64_t a, int32_t axis, bool keep) {
    switch (op) {
        case 0: RET(mlx_sum_axis(&r, at(a), axis, keep, gpu));
        case 1: RET(mlx_max_axis(&r, at(a), axis, keep, gpu));
        case 2: RET(mlx_logsumexp_axis(&r, at(a), axis, keep, gpu));
        case 3: RET(mlx_softmax_axis(&r, at(a), axis, true, gpu));
        case 4: RET(mlx_argmax_axis(&r, at(a), axis, keep, gpu));
        case 5: RET(mlx_argsort_axis(&r, at(a), axis, gpu));
        case 6: RET(mlx_cumsum_axis(&r, at(a), axis, false, true, (mlx_optional_dtype){0}, gpu));
        default: BAD("mp_axis: unknown operation");
    }
}
// v is a shape, the order of the axes, or the starts and then the stops of a slice.
uint64_t mp_dims(uint32_t op, uint64_t a, const int32_t *v, size_t n) {
    int one[8] = {1, 1, 1, 1, 1, 1, 1, 1};
    switch (op) {
        case 0: RET(mlx_reshape(&r, at(a), v, n, gpu));
        case 1: RET(mlx_transpose_axes(&r, at(a), v, n, gpu));
        case 2: RET(mlx_broadcast_to(&r, at(a), v, n, gpu));
        case 3: if (n > 16) BAD("mp_dims: too many axes"); RET(mlx_slice(&r, at(a), v, n / 2, v + n / 2, n / 2, one, n / 2, gpu));
        default: BAD("mp_dims: unknown operation");
    }
}
uint64_t mp_take(uint64_t a, uint64_t index, int32_t axis, bool along) {
    if (along) RET(mlx_take_along_axis(&r, at(a), at(index), axis, gpu));
    RET(mlx_take_axis(&r, at(a), at(index), axis, gpu));
}
uint64_t mp_where(uint64_t c, uint64_t a, uint64_t b) { RET(mlx_where(&r, at(c), at(a), at(b), gpu)); }
uint64_t mp_astype(uint64_t a, uint32_t dtype) { RET(mlx_astype(&r, at(a), (mlx_dtype)dtype, gpu)); }
static bool precise;
void mp_precise(bool on) { precise = on; }
uint64_t mp_view(uint64_t a, uint32_t dtype) { RET(mlx_view(&r, at(a), (mlx_dtype)dtype, gpu)); }
uint64_t mp_from_fp8(uint64_t a, uint32_t dtype) { RET(mlx_from_fp8(&r, at(a), (mlx_dtype)dtype, gpu)); }
uint64_t mp_concat(const uint64_t *v, size_t n, int32_t axis) {
    mlx_vector_array list = mlx_vector_array_new();
    for (size_t i = 0; i < n; i++) mlx_vector_array_append_value(list, at(v[i]));
    mlx_array r = mlx_array_new();
    int rc = mlx_concatenate_axis(&r, list, axis, gpu);
    mlx_vector_array_free(list);
    return put(rc, r);
}

// The block-scaled formats of MLX: nvfp4 (E2M1 codes, E4M3 scales, groups of 16) and mxfp8 (E4M3 codes, power of two scales, 32).
static const char *mode(bool fp8) { return fp8 ? "mxfp8" : "nvfp4"; }
uint64_t mp_dequantize(uint64_t w, uint64_t scales, bool fp8, uint32_t dtype) {
    const mlx_array none = {0};
    RET(mlx_dequantize(&r, at(w), at(scales), none, none_int, none_int, mode(fp8), none, (mlx_optional_dtype){(mlx_dtype)dtype, true}, gpu));
}
// x * W^T, where the matrix of each product is picked by index from the first axis of w. With sorted, the index must go up. MLX
// does not check that, and wrong numbers come out if it does not.
uint64_t mp_gather_qmm(uint64_t x, uint64_t w, uint64_t scales, uint64_t index, bool fp8, bool sorted) {
    const mlx_array none = {0};
    RET(mlx_gather_qmm(&r, at(x), at(w), at(scales), none, none, at(index), true, none_int, none_int, mode(fp8), none, sorted, gpu));
}

// A Metal function that the caller brings as text: the body in source, and what stands before it in header. Its inputs are in0, in1,
// and so on, and its output is out, as f32, or with half as bfloat16 unless mp_precise is on. The grid has columns, rows, and the most
// columns of a thread group. The name stands for the text, which is read once.
// The text can call rounded(x), which rounds to a bfloat16 unless mp_precise has turned that off.
uint64_t mp_kernel(const uint8_t *name, size_t name_len, const uint8_t *header, size_t header_len, const uint8_t *source, size_t source_len,
                   const uint64_t *in, size_t n, const int32_t *shape, size_t dims, const int32_t *grid, size_t grid_dims, bool half) {
    static struct { char name[32]; bool precise; mlx_fast_metal_kernel kernel; } made[256];
    static size_t count;
    char key[32];
    if (grid_dims != 3 || n > 8 || name_len >= sizeof key) BAD("mp_kernel: bad arguments");
    memcpy(key, name, name_len);
    key[name_len] = 0;
    size_t k = 0;
    while (k < count && (strcmp(made[k].name, key) || made[k].precise != precise)) k++;
    if (k == count) {
        if (count == sizeof made / sizeof made[0]) BAD("mp_kernel: too many functions");
        char *h, *s = strndup((const char *)source, source_len);
        if (asprintf(&h, "inline float rounded(float x) { return %s; }\n%.*s", precise ? "x" : "float(bfloat(x))", (int)header_len, (const char *)header) < 0 || !s) abort();
        mlx_vector_string ins = mlx_vector_string_new(), outs = mlx_vector_string_new_value("out");
        for (size_t i = 0; i < n; i++) mlx_vector_string_append_value(ins, (char[]){'i', 'n', (char)('0' + i), 0});
        made[k].kernel = mlx_fast_metal_kernel_new(key, ins, outs, s, h, true, false);
        memcpy(made[k].name, key, sizeof key);
        made[k].precise = precise;
        mlx_vector_string_free(ins);
        mlx_vector_string_free(outs);
        free(h);
        free(s);
        if (err[0] || !made[k].kernel.ctx) BAD("mp_kernel: MLX does not take the function");
        count++;
    }
    mlx_fast_metal_kernel_config config = mlx_fast_metal_kernel_config_new();
    mlx_vector_array list = mlx_vector_array_new(), out = mlx_vector_array_new();
    mlx_array r = mlx_array_new();
    for (size_t i = 0; i < n; i++) mlx_vector_array_append_value(list, at(in[i]));
    int rc = mlx_fast_metal_kernel_config_add_output_arg(config, shape, dims, half && !precise ? MLX_BFLOAT16 : MLX_FLOAT32);
    if (!rc) rc = mlx_fast_metal_kernel_config_set_grid(config, grid[0], grid[1], 1);
    if (!rc) rc = mlx_fast_metal_kernel_config_set_thread_group(config, grid[0] < grid[2] ? grid[0] : grid[2], 1, 1);
    if (!rc) rc = mlx_fast_metal_kernel_apply(&out, made[k].kernel, list, config, gpu);
    if (!rc) rc = mlx_vector_array_get(&r, out, 0);
    mlx_vector_array_free(list);
    mlx_vector_array_free(out);
    mlx_fast_metal_kernel_config_free(config);
    return put(rc, r);
}

// x * w rounded to bfloat16, for x and w that are bfloat16 numbers. MLX adds up in f32. With mp_precise the product stays f32.
uint64_t mp_project(uint64_t x, uint64_t w) {
    mlx_array a = mlx_array_new(), b = mlx_array_new(), r = mlx_array_new();
    mlx_dtype type = precise ? MLX_FLOAT32 : MLX_BFLOAT16;
    int rc = mlx_astype(&a, at(x), type, gpu);
    if (!rc) rc = mlx_astype(&b, at(w), type, gpu);
    if (!rc) rc = mlx_matmul(&r, a, b, gpu);
    mlx_array_free(a);
    mlx_array_free(b);
    return put(rc, r);
}

// The functions of MLX for the drafter. x is [.., t, n]: every row over its root mean square, times w.
uint64_t mp_norm(uint64_t x, uint64_t w, float eps) { RET(mlx_fast_rms_norm(&r, at(x), at(w), eps, gpu)); }
// Turns the rows by the angles of the positions from offset on. Value i goes with value i + n / 2.
uint64_t mp_rope(uint64_t x, float base, int32_t offset) {
    RET(mlx_fast_rope(&r, at(x), mlx_array_dim(at(x), -1), false, (mlx_optional_float){.value = base, .has_value = true}, 1, offset, mlx_array_empty, gpu));
}
// Attention without a mask.
uint64_t mp_attend(uint64_t q, uint64_t k, uint64_t v, float scale) {
    RET(mlx_fast_scaled_dot_product_attention(&r, at(q), at(k), at(v), scale, -1, "", mlx_array_empty, mlx_array_empty, false, gpu));
}

// a with x in place of its rows from start on, in the type of a. MLX writes into the buffer of a if nobody else holds a.
uint64_t mp_put(uint64_t a, uint64_t x, int32_t start) {
    const int *shape = mlx_array_shape(at(a)), *part = mlx_array_shape(at(x));
    size_t dims = mlx_array_ndim(at(a));
    int from[8] = {start}, to[8], one[8] = {1, 1, 1, 1, 1, 1, 1, 1};
    if (!shape || !part || dims == 0 || dims > 8 || dims != mlx_array_ndim(at(x)) || start < 0 || start > shape[0] - part[0]) BAD("mp_put: the rows do not fit");
    for (size_t i = 0; i < dims; i++) to[i] = shape[i];
    to[0] = start + part[0];
    RET(mlx_slice_update(&r, at(a), at(x), from, dims, to, dims, one, dims, gpu));
}

// To bfloat16 and back in one step, unless mp_precise has turned that off.
uint64_t mp_rounded(uint64_t a) {
    if (precise) RET(mlx_array_set(&r, at(a)));
    static const char name[] = "rounded", source[] = "uint i = thread_position_in_grid.x; out[i] = rounded(in0[i]);";
    int32_t grid[3] = {(int32_t)mlx_array_size(at(a)), 1, 64};
    return mp_kernel((const uint8_t *)name, sizeof name - 1, NULL, 0, (const uint8_t *)source, sizeof source - 1, &a, 1,
                     mlx_array_shape(at(a)), mlx_array_ndim(at(a)), grid, 3, false);
}

static int32_t eval(const uint64_t *v, size_t n) {
    if (err[0]) return -1;
    mlx_vector_array list = mlx_vector_array_new();
    for (size_t i = 0; i < n; i++) mlx_vector_array_append_value(list, at(v[i]));
    int rc = mlx_eval(list);
    mlx_vector_array_free(list);
    return rc || err[0] ? -1 : 0;
}
int32_t mp_eval(const uint64_t *v, size_t n) { return eval(v, n); }
// Copies the values to dst, whose length must match.
int32_t mp_read(uint64_t a, uint8_t *dst, size_t len) {
    if (err[0]) return -1;
    mlx_array flat = mlx_array_new();
    uint64_t h;
    int rc = mlx_contiguous(&flat, at(a), false, gpu);
    h = (uint64_t)(uintptr_t)flat.ctx;
    if (!rc) rc = eval(&h, 1);
    if (!rc && mlx_array_nbytes(flat) != len) { on_error("mp_read: the length does not match", NULL); rc = -1; }
    if (!rc) memcpy(dst, mlx_array_data_uint8(flat), len);
    mlx_array_free(flat);
    return rc ? -1 : 0;
}
