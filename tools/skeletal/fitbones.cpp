// Fit linear blend skinning to a vertex animation with Dem Bones.
// usage: fitbones in out nBones nnz [iters] [init.out [lock]]
// in:  int nV, nF, nT; float u[nV*3]; float v[nF*nV*3]; int t[nT*3]
// out: int nB, nV, nF; float w[nB*nV]; float m[nF*nB*12] (rows 0-2 of each 4x4 bone matrix)
// init.out: the bone transforms of an earlier fit of the same animation start the fit; with lock they
// stay as they are and only the weights are fitted
// Build: g++ -O2 -fopenmp -std=c++17 -I<dem-bones>/include -I/usr/include/eigen3 fitbones.cpp -o fitbones
#include <DemBones/DemBones.h>
#include <cstdio>
#include <cstdlib>
#include <vector>
using namespace Dem;

struct Fit : DemBones<double, float> {
	double prev = 1e30; int calm = 0;
	void cbInitSplitEnd() { fprintf(stderr, "  init: %d bones\n", nB); }
	bool cbIterEnd() {
		double e = rmse();
		fprintf(stderr, "  iter %d rmse %.5f\n", iter, e);
		calm = ( prev - e < 1e-4 * prev ) ? calm + 1 : 0;
		prev = e;
		return calm >= 5;
	}
};

int main( int argc, char** argv ) {
	if ( argc < 5 ) { fprintf(stderr, "usage: fitbones in out nBones nnz [iters]\n"); return 1; }
	FILE* f = fopen(argv[1], "rb");
	int nV, nF, nT;
	fread(&nV, 4, 1, f); fread(&nF, 4, 1, f); fread(&nT, 4, 1, f);
	std::vector<float> u(nV * 3), v((size_t)nF * nV * 3); std::vector<int> t(nT * 3);
	fread(u.data(), 4, u.size(), f); fread(v.data(), 4, v.size(), f); fread(t.data(), 4, t.size(), f);
	fclose(f);

	Fit d;
	d.nV = nV; d.nS = 1; d.nF = nF; d.nB = atoi(argv[3]); d.nnz = atoi(argv[4]);
	d.nIters = argc > 5 ? atoi(argv[5]) : 100;
	d.fStart.resize(2); d.fStart << 0, nF;
	d.subjectID = Eigen::VectorXi::Zero(nF);
	d.u.resize(3, nV);
	for ( int i = 0; i < nV; i++ ) for ( int c = 0; c < 3; c++ ) d.u(c, i) = u[i * 3 + c];
	d.v.resize(3 * nF, nV);
	for ( int k = 0; k < nF; k++ ) for ( int i = 0; i < nV; i++ ) for ( int c = 0; c < 3; c++ )
		d.v(3 * k + c, i) = v[((size_t)k * nV + i) * 3 + c];
	d.fv.resize(nT);
	for ( int p = 0; p < nT; p++ ) d.fv[p] = { t[p * 3], t[p * 3 + 1], t[p * 3 + 2] };

	if ( argc > 6 ) {
		FILE* g = fopen(argv[6], "rb");
		int nB, nV0, nF0;
		if ( !g || fread(&nB, 4, 1, g) != 1 || fread(&nV0, 4, 1, g) != 1 || fread(&nF0, 4, 1, g) != 1 || nF0 != nF ) {
			fprintf(stderr, "bad init file %s\n", argv[6]); return 1;
		}
		fseek(g, 12 + 4L * nB * nV0, SEEK_SET);
		d.nB = nB;
		d.m = Eigen::MatrixXd::Identity(4, 4).replicate(nF, nB);
		for ( int k = 0; k < nF; k++ ) for ( int j = 0; j < nB; j++ ) for ( int r = 0; r < 3; r++ ) for ( int c = 0; c < 4; c++ ) {
			float x; if ( fread(&x, 4, 1, g) != 1 ) return 1; d.m(4 * k + r, 4 * j + c) = x;
		}
		fclose(g);
		d.lockM = Eigen::VectorXi::Constant(nB, argc > 7 ? 1 : 0);
		fprintf(stderr, "  %d bone transforms from %s%s\n", nB, argv[6], argc > 7 ? ", locked" : "");
	}

	d.compute();
	fprintf(stderr, "bones %d rmse %.5f\n", d.nB, d.rmse());

	Eigen::MatrixXd w = Eigen::MatrixXd(d.w);
	f = fopen(argv[2], "wb");
	fwrite(&d.nB, 4, 1, f); fwrite(&nV, 4, 1, f); fwrite(&nF, 4, 1, f);
	for ( int j = 0; j < d.nB; j++ ) for ( int i = 0; i < nV; i++ ) { float x = w(j, i); fwrite(&x, 4, 1, f); }
	for ( int k = 0; k < nF; k++ ) for ( int j = 0; j < d.nB; j++ ) for ( int r = 0; r < 3; r++ ) for ( int c = 0; c < 4; c++ ) {
		float x = d.m(4 * k + r, 4 * j + c); fwrite(&x, 4, 1, f);
	}
	fclose(f);
	return 0;
}
