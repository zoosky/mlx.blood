// Records for every Metal command buffer its GPU times and the functions in it. For DYLD_INSERT_LIBRARIES.
#import <Metal/Metal.h>
#import <objc/runtime.h>
#import <QuartzCore/QuartzCore.h>
#include <mach/mach_time.h>
static NSMutableArray *rows; static NSMutableDictionary *names; static NSMutableString *cur; static int barriers;
static IMP o_commit, o_pso, o_bar, o_d1, o_d2, o_new1, o_new2;
static NSString *last;
static void my_commit(id<MTLCommandBuffer> b, SEL s) {
    NSString *k = [cur copy]; int n = barriers; [cur setString:@""]; barriers = 0;
    CFTimeInterval at = CACurrentMediaTime();
    [b addCompletedHandler:^(id<MTLCommandBuffer> c) { @synchronized(rows) { [rows addObject:@[@(c.GPUStartTime), @(c.GPUEndTime), @(at), @(n), k]]; } }];
    ((void (*)(id, SEL))o_commit)(b, s);
}
static void my_pso(id e, SEL s, id p) { last = names[[NSValue valueWithNonretainedObject:p]] ?: [p label] ?: @"?"; ((void (*)(id, SEL, id))o_pso)(e, s, p); }
static void my_bar(id e, SEL s, NSUInteger x) { barriers++; ((void (*)(id, SEL, NSUInteger))o_bar)(e, s, x); }
static void my_d1(id e, SEL s, MTLSize a, MTLSize b) { [cur appendFormat:@"%@;", last]; ((void (*)(id, SEL, MTLSize, MTLSize))o_d1)(e, s, a, b); }
static void my_d2(id e, SEL s, MTLSize a, MTLSize b) { [cur appendFormat:@"%@;", last]; ((void (*)(id, SEL, MTLSize, MTLSize))o_d2)(e, s, a, b); }
static id my_new1(id d, SEL s, id<MTLFunction> f, NSError **e) { id p = ((id (*)(id, SEL, id, NSError **))o_new1)(d, s, f, e); if (p) names[[NSValue valueWithNonretainedObject:p]] = f.name; return p; }
static id my_new2(id d, SEL s, MTLComputePipelineDescriptor *q, NSUInteger o, id *r, NSError **e) { id p = ((id (*)(id, SEL, id, NSUInteger, id *, NSError **))o_new2)(d, s, q, o, r, e); if (p) names[[NSValue valueWithNonretainedObject:p]] = q.computeFunction.name; return p; }
static IMP swap(Class c, SEL s, IMP n) { Method m = class_getInstanceMethod(c, s); if (!m) { fprintf(stderr, "no %s\n", sel_getName(s)); return NULL; } IMP o = method_getImplementation(m); if (!class_addMethod(c, s, n, method_getTypeEncoding(m))) method_setImplementation(m, n); return o; }
static void done(void) {
    usleep(200000);
    FILE *f = fopen(getenv("GPU_OUT"), "w");
    @synchronized(rows) { for (NSArray *r in rows) fprintf(f, "%.7f\t%.7f\t%.7f\t%d\t%s\n", [r[0] doubleValue], [r[1] doubleValue], [r[2] doubleValue], [r[3] intValue], [r[4] UTF8String]); }
    fclose(f);
}
__attribute__((constructor)) static void start(void) {
    if (!getenv("GPU_OUT")) return;
    @autoreleasepool {
        rows = [NSMutableArray new]; names = [NSMutableDictionary new]; cur = [NSMutableString new];
        id<MTLDevice> d = MTLCreateSystemDefaultDevice(); id<MTLCommandBuffer> b = [[d newCommandQueue] commandBuffer];
        id<MTLComputeCommandEncoder> e = [b computeCommandEncoderWithDispatchType:MTLDispatchTypeConcurrent];
        o_commit = swap([b class], @selector(commit), (IMP)my_commit);
        o_pso = swap([e class], @selector(setComputePipelineState:), (IMP)my_pso);
        o_bar = swap([e class], @selector(memoryBarrierWithScope:), (IMP)my_bar);
        o_d1 = swap([e class], @selector(dispatchThreads:threadsPerThreadgroup:), (IMP)my_d1);
        o_d2 = swap([e class], @selector(dispatchThreadgroups:threadsPerThreadgroup:), (IMP)my_d2);
        o_new1 = swap([d class], @selector(newComputePipelineStateWithFunction:error:), (IMP)my_new1);
        o_new2 = swap([d class], @selector(newComputePipelineStateWithDescriptor:options:reflection:error:), (IMP)my_new2);
        [e endEncoding]; atexit(done);
    }
}
