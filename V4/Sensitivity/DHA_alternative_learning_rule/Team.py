# -*- coding: utf-8 -*-
# @Time     : 2/1/2023 10:48
# @Author   : Junyi
# @FileName: Team.py
# @Software  : PyCharm
# Observing PEP 8 coding style
import math
from itertools import product
from Individual import Individual
from Reality import Reality
import numpy as np


class Team:
    def __init__(self, m=None, index=None, alpha=None, reality=None):
        self.index = index
        self.m = m
        self.alpha = alpha
        self.policy_num = self.m // self.alpha
        self.individuals = []
        self.manager = None
        self.reality = reality
        self.policy = [0] * self.policy_num
        self.belief = [0] * self.m
        self.token = None
        self.token_active = None  # For extensions on delegation

    def form_individual_majority_view(self):
        for individual in self.individuals:
            superior_belief_pool = [other.belief for other in self.individuals
                                    if other.payoff > individual.payoff]
            if len(superior_belief_pool) == 0:
                # The best performing actors will not learn from peers
                individual.superior_majority_view = None
            else:
                majority_view = []
                for i in range(self.m):
                    temp = [belief[i] for belief in superior_belief_pool]
                    if sum(temp) > 0:
                        majority_view.append(1)
                    elif sum(temp) < 0:
                        majority_view.append(-1)
                    else:  # when there is no inclination as reference, agents will become uncertain
                        majority_view.append(0)
                individual.superior_majority_view = majority_view

    def adjust_majority_view_2_consensus(self, policy=None, learning_rule="random"):
        """
        Adjust the peer-derived majority view to be consistent with organizational consensus.

        Parameters
        ----------
        policy : list
            Organizational consensus at the policy level.
        learning_rule : str
            "random" preserves the original operationalization: whenever the peer-derived
            belief block conflicts with consensus, replace the entire block with a randomly
            generated consensus-consistent belief combination.

            "minimum_change" implements the alternative learning rule suggested by the
            reviewer: whenever a peer-derived belief block conflicts with a non-zero
            consensus, select randomly among the consensus-consistent belief combinations
            with the minimum Hamming distance from the original peer-derived reference.
            When consensus is zero, retain the original random-recombination rule.
        """
        if learning_rule not in ["random", "minimum_change"]:
            raise ValueError(
                "learning_rule must be either 'random' or 'minimum_change'."
            )

        for individual in self.individuals:
            if not individual.superior_majority_view:
                continue

            for index in range(self.policy_num):
                start = index * self.alpha
                end = (index + 1) * self.alpha
                current_view = individual.superior_majority_view[start:end]
                target_policy = policy[index]

                # If the peer-derived reference is already consistent with consensus,
                # no adjustment is required.
                if sum(current_view) == target_policy:
                    continue

                # Original operationalization: randomly regenerate the entire belief block.
                if learning_rule == "random":
                    individual.superior_majority_view[start:end] = \
                        self.reality.policy_2_belief(policy=target_policy)
                    continue

                # Alternative minimum-change rule.
                # Preserve the original treatment of zero consensus: agents learn from chaos.
                if target_policy == 0:
                    individual.superior_majority_view[start:end] = \
                        self.reality.policy_2_belief(policy=target_policy)
                    continue

                # Enumerate all belief combinations consistent with the established consensus.
                candidates = [
                    list(candidate)
                    for candidate in product([-1, 0, 1], repeat=self.alpha)
                    if sum(candidate) == target_policy
                ]

                # Compute the Hamming distance from the original peer-derived reference.
                distances = [
                    sum(
                        original != alternative
                        for original, alternative in zip(current_view, candidate)
                    )
                    for candidate in candidates
                ]

                # Retain only the alternatives requiring the least belief updating.
                min_distance = min(distances)
                closest_candidates = [
                    candidate
                    for candidate, distance in zip(candidates, distances)
                    if distance == min_distance
                ]

                # Randomly break ties among equally close consensus-consistent alternatives.
                selected_candidate = closest_candidates[
                    np.random.randint(len(closest_candidates))
                ]
                individual.superior_majority_view[start:end] = selected_candidate

    def confirm(self, policy=None):
        # individual first confirm to the supervision
        for individual in self.individuals:
            for index in range(self.policy_num):
                # if the supervision is zero, will retain the previous belief (lazy employee)
                if policy[index] == 0:
                    continue
                else:
                    if sum(individual.belief[index * self.alpha: (index + 1) * self.alpha]) != policy[index]:
                        individual.belief[index * self.alpha: (index + 1) * self.alpha] = self.reality.policy_2_belief(
                            policy=policy[index])
            individual.payoff = self.reality.get_payoff(belief=individual.belief)
            individual.policy = self.reality.belief_2_policy(belief=individual.belief)

    def learn(self):
        for individual in self.individuals:
            if individual.superior_majority_view is None:
                continue
            individual.learning_from_belief(belief=individual.superior_majority_view)


if __name__ == '__main__':
    # test
    m = 30
    n = 10
    lr = 0.3
    auto_lr = 0.5
    loop = 100
    version = "Rushed"
    reality = Reality(m=m, version=version)
