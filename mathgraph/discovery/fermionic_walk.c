// Apply pre-sampled rotations to batches of sector statevectors (mathgraph-zn2s).
// Each edge is one disjoint pair, or a loop for a number projector.
#include <complex.h>
#include <stdint.h>
#include <string.h>
#include <math.h>

void evolve(int batch, int steps, int length, int dim, double theta,
            const int32_t *offset, const int32_t *edges, const int32_t *draws,
            double complex *states) {
    const double c = cos(theta), s = sin(theta);
    for (int b = 0; b < batch; ++b) {
        for (int k = 0; k < steps; ++k) {
            double complex *v = states + dim;
            memcpy(v, states, dim * sizeof(*v));
            for (int l = 0; l < length; ++l) {
                int j = *draws++;
                for (int i = offset[j]; i < offset[j+1]; ++i) {
                    int a = edges[3*i], b2 = edges[3*i+1];
                    double t = s * edges[3*i+2];  // JW parity times coefficient sign
                    double complex x = v[a], y = v[b2];
                    v[a] = c*x - I*t*y;
                    v[b2] = c*y - I*t*x;
                }
            }
            states = v;
        }
        states += dim;
    }
}
