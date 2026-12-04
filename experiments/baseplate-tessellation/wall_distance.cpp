// The two planar caps connect otherwise disjoint through-hole and exterior
// walls.
#include <CGAL/Exact_predicates_inexact_constructions_kernel.h>
#include <CGAL/Surface_mesh.h>
#include <CGAL/boost/graph/IO/polygon_mesh_io.h>
#include <CGAL/squared_distance_3.h>
#include <algorithm>
#include <cmath>
#include <iomanip>
#include <iostream>
#include <limits>
#include <vector>

using K = CGAL::Exact_predicates_inexact_constructions_kernel;
using Mesh = CGAL::Surface_mesh<K::Point_3>;
using Face = Mesh::Face_index;

struct Wall {
  CGAL::Bbox_3 box;
  std::vector<K::Triangle_3> triangles;
};

// Euclidean separation is at least the distance between enclosing boxes.
double box_distance2(const CGAL::Bbox_3 &a, const CGAL::Bbox_3 &b) {
  double total = 0;
  for (int i = 0; i < 3; ++i) {
    double gap = std::max({0., a.min(i) - b.max(i), b.min(i) - a.max(i)});
    total += gap * gap;
  }
  return total;
}

int main(int argc, char **argv) {
  Mesh mesh;
  if (argc != 2 || !CGAL::IO::read_polygon_mesh(argv[1], mesh) ||
      mesh.is_empty() || !CGAL::is_triangle_mesh(mesh) ||
      !CGAL::is_closed(mesh))
    return 1;
  auto triangle = [&](Face f) {
    auto h = mesh.halfedge(f);
    return K::Triangle_3(mesh.point(mesh.source(h)), mesh.point(mesh.target(h)),
                         mesh.point(mesh.target(mesh.next(h))));
  };
  CGAL::Bbox_3 box;
  for (auto v : mesh.vertices())
    box += mesh.point(v).bbox();
  std::vector<bool> visited(mesh.number_of_faces());
  for (auto f : mesh.faces()) {
    auto t = triangle(f);
    double z = t[0].z();
    if (z == t[1].z() && z == t[2].z()) {
      if (z != box.zmin() && z != box.zmax()) {
        std::cerr << "Unsupported interior horizontal face\n";
        return 1;
      }
      visited[f.idx()] = true;
    }
  }
  std::vector<Wall> walls;
  for (auto seed : mesh.faces()) {
    if (visited[seed.idx()])
      continue;
    Wall wall;
    std::vector<Face> stack{seed};
    visited[seed.idx()] = true;
    while (!stack.empty()) {
      auto f = stack.back();
      stack.pop_back();
      auto t = triangle(f);
      wall.triangles.push_back(t);
      wall.box += t.bbox();
      for (auto h : CGAL::halfedges_around_face(mesh.halfedge(f), mesh)) {
        auto next = mesh.face(mesh.opposite(h));
        if (!visited[next.idx()]) {
          stack.push_back(next);
          visited[next.idx()] = true;
        }
      }
    }
    if (wall.box.zmin() != box.zmin() || wall.box.zmax() != box.zmax())
      return 1;
    walls.push_back(std::move(wall));
  }
  auto spans_plate = [&](const Wall &wall) { return wall.box == box; };
  if (walls.size() < 3 ||
      std::count_if(walls.begin(), walls.end(), spans_plate) != 1) {
    std::cerr
        << "Expected one exterior and at least two through-pocket walls\n";
    return 1;
  }
  auto outer = std::find_if(walls.begin(), walls.end(), spans_plate);
  std::iter_swap(outer, walls.begin());
  double rim2 = std::numeric_limits<double>::infinity(), land2 = rim2;
  for (size_t i = 0; i < walls.size(); ++i) {
    double &best = i == 0 ? rim2 : land2;
    for (size_t j = i + 1; j < walls.size(); ++j) {
      if (box_distance2(walls[i].box, walls[j].box) > best)
        continue;
      for (const auto &a : walls[i].triangles) {
        if (box_distance2(a.bbox(), walls[j].box) > best)
          continue;
        for (const auto &b : walls[j].triangles) {
          if (box_distance2(a.bbox(), b.bbox()) <= best)
            best = std::min(best, CGAL::squared_distance(a, b));
        }
      }
    }
  }
  std::cout << std::setprecision(15) << "pockets " << walls.size() - 1
            << "\nmin_pocket_to_exterior_mm " << std::sqrt(rim2)
            << "\nmin_pocket_to_pocket_mm " << std::sqrt(land2) << '\n';
}
