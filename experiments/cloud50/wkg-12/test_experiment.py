from itertools import combinations_with_replacement, permutations
import unittest

from run import features, instances, relabel, verify_spectrum


class ExactOracleTests(unittest.TestCase):
    def test_six_vertex_labels_against_all_permutations(self):
        graphs = [edges for edges in instances(4) if len(edges) == 6]
        self.assertEqual(len(graphs), 2)
        for left, right in combinations_with_replacement(graphs, 2):
            left_features = features(left)
            right_features = features(right)
            found_isomorphism = False
            for permutation in permutations(range(6)):
                permuted = relabel(left, permutation)
                self.assertEqual(features(permuted), left_features)
                found_isomorphism |= permuted == right
            self.assertEqual(left_features[0] == right_features[0], found_isomorphism)

    def test_trace_oracle_rejects_wrong_cycle_length(self):
        edges = next(instances(4))
        verify_spectrum(edges, 4)
        with self.assertRaisesRegex(ValueError, "trace at power 3"):
            verify_spectrum(edges, 3)
