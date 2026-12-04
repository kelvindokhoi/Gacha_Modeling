#Imports
import random

#PARAMATERS
NUM_TRIALS = 10_000
SEED = 6767 + sum([ord(x) for x in "HUSS! HUSS! HUSS!"]) * 69
random.seed(SEED)

HSR_params = {
    "base_rate" : 0.6/100,
    "soft_pity_start" : None,
    "soft_pity_step" : 6/100,
    "hard_pity" : 90,
    "featured_prob" : 50/100,
    "number_of_other_high_quality_char" : 7,
    "pull_budget" : {
        "F2P" : 90,
        "Monthly Pass" : 110
        }, #random number, change later with monthly data
    "bonus_pull": None,
    "guarantee_after_loss": True,
    "first_featured_guarantee": None,
}
AE_params = {
    "base_rate" : 0.8/100,
    "soft_pity_start" : 66,
    "soft_pity_step" : 5/100,
    "hard_pity" : 80,
    "featured_prob" : 50/100,
    "number_of_other_high_quality_char" : 8,
    "pull_budget" : {
        "F2P" : 90,
        "Monthly Pass" : 110
        }, #random number, change later with monthly data
    "bonus_pull": {
        "milestone": [30,60,*[240*(i+1) for i in range(10)]],
        "extra": ["urgent", "tickets", *["token"] * 10],
    },
    "guarantee_after_loss": False,
    "first_featured_guarantee": 120,
}

class GachaSystem:
    def __init__(self,params,failsafe5050=False):
        self.params = params
        self.featured_copy = 0
        self.season = 0
        self.first_copy_milestone = None
        self.history = []
        self.extra_history = []
        self.pity = 0
        self.pull_number = 0
        self.extra_pull_count = 0
        self.failsafe5050 = failsafe5050
        self.guaranteed = False
        self.won_featured_on_regular_pull = False
        self.next_banner_tickets = 0
        self.tokens = 0

    def pull_helper(self,rate):
        return random.random() < rate

    def record_history(self,win=True):
        self.history.append((self.pull_number,win))

    def record_extra_history(self,extra_pull_number,win=True):
        self.extra_history.append((self.pull_number,extra_pull_number,win))

    def record_win(self):
        self.featured_copy += 1
        self.won_featured_on_regular_pull = True
        if self.first_copy_milestone is None:
            self.first_copy_milestone = self.pull_number

    def record_extra_win(self):
        self.featured_copy += 1
        if self.first_copy_milestone is None:
            self.first_copy_milestone = self.pull_number

    def current_rate(self):
        start = self.params["soft_pity_start"]
        bonus_rate = 0
        if start is not None and self.pity >= start:
            bonus_rate = (self.pity - start + 1) * self.params["soft_pity_step"]
        return min(self.params["base_rate"] + bonus_rate, 1)

    def wins_featured(self):
        if self.guaranteed:
            self.guaranteed = False
            return True
        if self.pull_helper(self.params["featured_prob"]):
            return True
        others = self.params["number_of_other_high_quality_char"]
        if self.failsafe5050 and self.pull_helper(1 / (1 + others)):
            return True
        self.guaranteed = self.params["guarantee_after_loss"]
        return False

    def first_featured_guarantee_due(self):
        cap = self.params["first_featured_guarantee"]
        return cap is not None and self.pull_number == cap and not self.won_featured_on_regular_pull

    def pull(self):
        self.pull_number += 1
        self.pity += 1
        if self.first_featured_guarantee_due():
            self.pity = 0
            self.record_win()
            self.record_history()
        elif self.pity >= self.params["hard_pity"] or self.pull_helper(self.current_rate()):
            self.pity = 0
            if self.wins_featured():
                self.record_win()
                self.record_history()
            else:
                self.record_history(False)
        self.claim_bonus()

    def urgent_pulls(self):
        for extra_pull_number in range(10):
            self.extra_pull_count += 1
            if self.pull_helper(self.params["base_rate"]):
                if self.wins_featured():
                    self.record_extra_win()
                    self.record_extra_history(extra_pull_number)
                else:
                    self.record_extra_history(extra_pull_number, False)

    def claim_bonus(self):
        bonus = self.params["bonus_pull"]
        if bonus is None or self.pull_number not in bonus["milestone"]:
            return
        reward = bonus["extra"][bonus["milestone"].index(self.pull_number)]
        if reward == "urgent":
            self.urgent_pulls()
        elif reward == "tickets":
            self.next_banner_tickets += 10
        elif reward == "token":
            self.tokens += 1

    def new_season(self):
        self.season += 1
        self.pull_number = 0
        self.featured_copy = 0
        self.first_copy_milestone = None
        self.won_featured_on_regular_pull = False
