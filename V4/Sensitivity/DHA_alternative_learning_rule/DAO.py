# -*- coding: utf-8 -*-
# @Time     : 7/19/2022 19:05
# @Author   : Junyi
# @FileName: Superior.py
# @Software  : PyCharm
# Observing PEP 8 coding style
import math
from Individual import Individual
from Team import Team
from Reality import Reality
import numpy as np


class DAO:
    def __init__(self, m=None, n=None, reality=None, lr=None, group_size=None,
                 alpha=3):
        """
        :param m: problem space
        :param n: the number of agents
        :param reality: to provide feedback
        """
        self.m = m  # state length
        self.n = n  # the number of subunits under this superior
        if self.m % alpha != 0:
            raise ValueError("m is not dividable by {0}".format(alpha))
        self.alpha = alpha  # The aggregation degree
        self.policy_num = self.m // self.alpha
        self.reality = reality
        self.lr = lr  # learning from consensus
        self.group_size = group_size
        self.consensus = [0] * self.policy_num
        self.consensus_payoff = 0
        self.teams = []
        for i in range(self.n // self.group_size):
            team = Team(m=self.m, index=i, alpha=self.alpha, reality=self.reality)
            for _ in range(self.group_size):
                individual = Individual(m=self.m, alpha=self.alpha, reality=self.reality, lr=self.lr)
                team.individuals.append(individual)
            self.teams.append(team)
        self.performance_across_time = []
        self.variance_across_time = []
        self.diversity_across_time = []
        self.consensus_performance_across_time = []
        self.cv_across_time = []
        self.entropy_across_time = []
        self.antagonism_across_time = []

    def search(self, threshold_ratio=None, token=False):
        # Consensus Formation
        new_consensus = []
        individuals = []
        for team in self.teams:
            individuals += team.individuals
        for individual in individuals:
            individual.policy = self.reality.belief_2_policy(belief=individual.belief)

        if not token:
            threshold = threshold_ratio * self.n
            for i in range(self.policy_num):
                crowd_opinion = [individual.policy[i] for individual in individuals]
                positive_count = sum([1 for each in crowd_opinion if each == 1])
                negative_count = sum([1 for each in crowd_opinion if each == -1])
                if (positive_count > threshold) and sum(crowd_opinion) > 0:
                    new_consensus.append(1)
                elif (negative_count > threshold) and sum(crowd_opinion) < 0:
                    new_consensus.append(-1)
                else:
                    new_consensus.append(0)

        else:  # With token
            threshold = threshold_ratio * sum([individual.token for individual in individuals])
            for i in range(self.policy_num):
                overall_sum = sum([individual.policy[i] * individual.token for individual in individuals])
                positive_count = sum([individual.token for individual in individuals if individual.policy[i] == 1])
                negative_count = sum([individual.token for individual in individuals if individual.policy[i] == -1])
                if (positive_count > threshold) and overall_sum > 0:
                    new_consensus.append(1)
                elif (negative_count > threshold) and overall_sum < 0:
                    new_consensus.append(-1)
                else:
                    new_consensus.append(0)
        self.consensus = new_consensus
        self.consensus_payoff = self.reality.get_policy_payoff(policy=new_consensus)
        # 1) Generate and 2) adjust the superior majority view and then 3) learn from it
        for team in self.teams:
            team.form_individual_majority_view()
            team.adjust_majority_view_2_consensus(policy=self.consensus, learning_rule="minimum_change")
            team.learn()
        performance_list = []
        for team in self.teams:
            performance_list += [individual.payoff for individual in team.individuals]
        self.performance_across_time.append(sum(performance_list) / len(performance_list))
        self.variance_across_time.append(np.std(performance_list))
        self.diversity_across_time.append(self.get_diversity())
        self.consensus_performance_across_time.append(self.consensus_payoff)
        cv = np.var(performance_list) / np.mean(performance_list)
        self.cv_across_time.append(cv)
        self.entropy_across_time.append(self.get_entropy_binary())
        self.antagonism_across_time.append(self.get_antagonism_binary())

    def incentive_search(self, threshold_ratio=None, incentive=1, inactive_rate=None):
        new_consensus = []
        individuals = []
        for team in self.teams:
            individuals += team.individuals
        for individual in individuals:
            individual.policy = self.reality.belief_2_policy(belief=individual.belief)
        for individual in individuals:
            if np.random.uniform(0, 1) < inactive_rate:  # if inactive, e.g., 0.2
                if np.random.uniform(0, 1) < incentive:   # if incentivized, e.g., 0.8
                    individual.active = 1
                else:
                    individual.active = 0
            else:
                individual.active = 1
        threshold = threshold_ratio * sum([individual.token for individual in individuals])
        # consider the active status
        for i in range(self.policy_num):
            overall_sum = sum([individual.policy[i] * individual.token * individual.active for individual in individuals])
            positive_count = sum([individual.token for individual in individuals if (individual.policy[i] == 1) and (individual.active == 1)])
            negative_count = sum([individual.token for individual in individuals if (individual.policy[i] == -1) and (individual.active == 1)])
            if (positive_count > threshold) and overall_sum > 0:
                new_consensus.append(1)
            elif (negative_count > threshold) and overall_sum < 0:
                new_consensus.append(-1)
            else:
                new_consensus.append(0)
        self.consensus = new_consensus
        self.consensus_payoff = self.reality.get_policy_payoff(policy=new_consensus)
        # 1) Generate and 2) adjust the superior majority view and 3) learn from it
        for team in self.teams:
            team.form_individual_majority_view()
            team.adjust_majority_view_2_consensus(policy=self.consensus)
            team.learn()
        performance_list = []
        for team in self.teams:
            performance_list += [individual.payoff for individual in team.individuals]
        self.performance_across_time.append(sum(performance_list) / len(performance_list))
        self.variance_across_time.append(np.std(performance_list))
        self.diversity_across_time.append(self.get_diversity())
        self.consensus_performance_across_time.append(self.consensus_payoff)
        cv = np.var(performance_list) / np.mean(performance_list)
        self.cv_across_time.append(cv)
        self.entropy_across_time.append(self.get_entropy_binary())
        self.antagonism_across_time.append(self.get_antagonism_binary())

    def get_diversity(self):
        diversity = 0
        individuals = []
        for team in self.teams:
            individuals += team.individuals
        belief_pool = [individual.belief for individual in individuals]
        for index, individual in enumerate(individuals):
            selected_pool = belief_pool[index + 1::]
            one_pair_diversity = [self.get_distance(individual.belief, belief) for belief in selected_pool]
            diversity += sum(one_pair_diversity)
        return diversity / self.m / (self.n - 1) / self.n * 2

    def get_distance(self, a=None, b=None):
        acc = 0
        for i in range(self.m):
            if a[i] != b[i]:
                acc += 1
        return acc

    def get_gini(self):
        array = []
        for team in self.teams:
            for individual in team.individuals:
                array.append(individual.token)
        array = sorted(array)
        n = len(array)
        coefficient = 0
        for i, value in enumerate(array):
            coefficient += (2 * i - n) * value
        coefficient /= n * sum(array)
        return coefficient

    def turnover(self, turnover_rate=None):
        if turnover_rate:
            for team in self.teams:
                for individual in team.individuals:
                    individual.turnover(turnover_rate=turnover_rate)

    def experimentation(self, experimentation_rate=None):
        if experimentation_rate:
            for team in self.teams:
                for individual in team.individuals:
                    individual.experimentation(experimentation_rate=experimentation_rate)

    def get_entropy_binary(self):
        """
        Compute average Shannon entropy across dimensions,
        considering only {-1, 1} beliefs and ignoring 0's.
        Entropy is maximal when -1 and 1 are equally common
        among non-zero beliefs.
        """
        individuals = []
        for team in self.teams:
            individuals += team.individuals

        belief_matrix = np.array([ind.belief for ind in individuals])
        n, m = belief_matrix.shape

        entropies = []
        for dim in range(m):
            # Take all beliefs for this dimension (including zeros)
            beliefs_dim = belief_matrix[:, dim]

            # Count frequency of -1, 0, and 1 (or any values present)
            values, counts = np.unique(beliefs_dim, return_counts=True)
            probs = counts / len(beliefs_dim)

            # Shannon entropy (natural log)
            H = -np.sum([p * math.log(p) for p in probs if p > 0])
            entropies.append(H)

        return np.mean(entropies)

    def get_antagonism_binary(self):
        """
        Compute average binary antagonism across dimensions,
        considering only {-1, 1} beliefs and ignoring 0's (neutral opinions).

        Per dimension:
            p = share of +1 among non-zero beliefs
            A = 4 * p * (1 - p)   # ranges from 0 (unanimity) to 1 (perfect two-camp balance)
        """
        # Collect all individuals' beliefs into an array: shape (n, m)
        individuals = [ind for team in self.teams for ind in team.individuals]
        belief_matrix = np.array([ind.belief for ind in individuals], dtype=int)
        n, m = belief_matrix.shape

        antagonism_values = []
        for j in range(m):
            col = belief_matrix[:, j]
            nz = col[col != 0]  # ignore neutrals
            if nz.size == 0:
                antagonism_values.append(0.0)  # no extremes, so antagonism = 0
                continue

            p = np.mean(nz == 1)  # fraction of +1 among non-zeros
            antagonism_values.append(4.0 * p * (1.0 - p))

        return float(np.mean(antagonism_values))

if __name__ == '__main__':
    import pickle
    import matplotlib.pyplot as plt

    # ================================================================
    # Parameters
    # ================================================================
    m = 90
    n = 350
    search_loop = 300
    repetition = 50

    lr = 0.3
    alpha = 3
    group_size = 7  # the smallest group size in Fang's model: 7
    threshold_ratio = 0.5

    # ================================================================
    # Containers for repeated simulations
    # Each element stores one complete trajectory from one repetition.
    # After 100 repetitions, each container has shape 100 x 300.
    # ================================================================
    performance_hyper = []
    consensus_hyper = []
    diversity_hyper = []
    variance_hyper = []
    cv_hyper = []
    entropy_hyper = []
    antagonism_hyper = []

    # ================================================================
    # Monte Carlo repetitions
    # ================================================================
    for rep in range(repetition):

        # Generate a new reality and a new DAO for every repetition
        reality = Reality(
            m=m,
            version="Rushed",
            alpha=alpha
        )

        dao = DAO(
            m=m,
            n=n,
            reality=reality,
            lr=lr,
            group_size=group_size,
            alpha=alpha
        )

        # Run one DAO realization over time
        for period in range(search_loop):
            dao.search(
                threshold_ratio=threshold_ratio,
                token=False
            )

        # Store complete time trajectories for this repetition
        performance_hyper.append(dao.performance_across_time)
        consensus_hyper.append(dao.consensus_performance_across_time)
        diversity_hyper.append(dao.diversity_across_time)
        variance_hyper.append(dao.variance_across_time)
        cv_hyper.append(dao.cv_across_time)
        entropy_hyper.append(dao.entropy_across_time)
        antagonism_hyper.append(dao.antagonism_across_time)

        print("Replication {0}/{1} completed".format(rep + 1, repetition))

    # ================================================================
    # Convert repeated trajectories to NumPy arrays
    # Shape: repetition x search_loop, e.g., 100 x 300
    # ================================================================
    performance_hyper = np.array(performance_hyper)
    consensus_hyper = np.array(consensus_hyper)
    diversity_hyper = np.array(diversity_hyper)
    variance_hyper = np.array(variance_hyper)
    cv_hyper = np.array(cv_hyper)
    entropy_hyper = np.array(entropy_hyper)
    antagonism_hyper = np.array(antagonism_hyper)

    # ================================================================
    # Average across repetitions at each iteration
    # Each *_final variable is a list of length search_loop.
    # ================================================================
    performance_final = np.mean(performance_hyper, axis=0).tolist()
    consensus_final = np.mean(consensus_hyper, axis=0).tolist()
    diversity_final = np.mean(diversity_hyper, axis=0).tolist()
    variance_final = np.mean(variance_hyper, axis=0).tolist()
    cv_final = np.mean(cv_hyper, axis=0).tolist()
    entropy_final = np.mean(entropy_hyper, axis=0).tolist()
    antagonism_final = np.mean(antagonism_hyper, axis=0).tolist()

    # ================================================================
    # Save mean trajectories
    # ================================================================
    with open("dao_performance", "wb") as out_file:
        pickle.dump(performance_final, out_file)

    with open("dao_consensus_performance", "wb") as out_file:
        pickle.dump(consensus_final, out_file)

    with open("dao_diversity", "wb") as out_file:
        pickle.dump(diversity_final, out_file)

    with open("dao_variance", "wb") as out_file:
        pickle.dump(variance_final, out_file)

    print("Mean trajectories saved successfully.")

    # ================================================================
    # Figures based on mean trajectories across repetitions
    # ================================================================
    x = range(search_loop)

    # Performance
    plt.plot(x, performance_final, "k-", label="Mean Performance")
    plt.plot(x, consensus_final, "r-", label="Consensus Performance")
    plt.title("DAO Performance ({0} Repetitions)".format(repetition))
    plt.xlabel("Iteration", fontweight="bold", fontsize=10)
    plt.ylabel("Performance", fontweight="bold", fontsize=10)
    plt.legend(frameon=False, ncol=2, fontsize=10)
    plt.savefig(
        "DAO_performance.png",
        transparent=False,
        dpi=1200,
        bbox_inches="tight"
    )
    plt.show()
    plt.close()

    # Diversity
    plt.plot(x, diversity_final, "k-", label="DAO")
    plt.xlabel("Iteration", fontweight="bold", fontsize=10)
    plt.ylabel("Diversity", fontweight="bold", fontsize=10)
    plt.title("DAO Diversity ({0} Repetitions)".format(repetition))
    plt.legend(frameon=False, fontsize=10)
    plt.savefig(
        "DAO_diversity.png",
        transparent=False,
        dpi=1200,
        bbox_inches="tight"
    )
    plt.show()
    plt.close()

    # Variance
    plt.plot(x, variance_final, "k-", label="DAO")
    plt.xlabel("Iteration", fontweight="bold", fontsize=10)
    plt.ylabel("Variance", fontweight="bold", fontsize=10)
    plt.title("DAO Variance ({0} Repetitions)".format(repetition))
    plt.legend(frameon=False, fontsize=10)
    plt.savefig(
        "DAO_variance.png",
        transparent=False,
        dpi=1200,
        bbox_inches="tight"
    )
    plt.show()
    plt.close()
