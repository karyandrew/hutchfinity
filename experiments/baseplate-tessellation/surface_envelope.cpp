// Compile with C++17 and CGAL 5.6 or compatible. Coordinates are millimetres.
#include <CGAL/Exact_predicates_inexact_constructions_kernel.h>
#include <CGAL/Polyhedral_envelope.h>
#include <CGAL/Surface_mesh.h>
#include <CGAL/boost/graph/IO/polygon_mesh_io.h>
#include <iostream>

using Mesh = CGAL::Surface_mesh<
    CGAL::Exact_predicates_inexact_constructions_kernel::Point_3>;

bool read_closed_mesh(const char *path, Mesh &mesh) {
  return CGAL::IO::read_polygon_mesh(path, mesh) && !mesh.is_empty() &&
         CGAL::is_triangle_mesh(mesh) && CGAL::is_closed(mesh);
}

int main(int argc, char **argv) {
  Mesh reference, candidate;
  if (argc != 3 || !read_closed_mesh(argv[1], reference) ||
      !read_closed_mesh(argv[2], candidate)) {
    std::cerr << "Expected two nonempty, closed triangle meshes\n";
    return 1;
  }
  constexpr double budget_mm = 0.05;
  using Envelope = CGAL::Polyhedral_envelope<
      CGAL::Exact_predicates_inexact_constructions_kernel>;
  bool forward = Envelope(reference, budget_mm)(candidate);
  bool reverse = Envelope(candidate, budget_mm)(reference);
  std::cout << "candidate_in_reference_envelope " << forward
            << "\nreference_in_candidate_envelope " << reverse
            << "\nmutual_envelope_pass " << (forward && reverse) << '\n';
}
