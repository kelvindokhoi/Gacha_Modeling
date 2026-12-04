#Imports
import random

#PARAMATERS
NUM_TRIALS = 10_000
SEED = 6767 + sum([ord(x) for x in "HUSS! HUSS! HUSS!"])
random.seed(SEED)

HSR_params = {
    "base_rate" : 0.6/100,
    "soft_pity_start" : 74,
    "soft_pity_step" : 6/100,
    "hard_pity" : 90,
    "featured_prob" : 50/100,
    "number_of_other_high_quality_char" : 7,
    "pull_budget" : {
        "F2P" : 90,
        "Monthly Pass" : 110
        }, #random number, change later with monthly data
    "bonus_pull": None
}
AE_params = {
    "base_rate" : 0.8/100,
    "soft_pity_start" : 65,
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
        "extra": [10,10,*["char"]*10],
    }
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

    def pull_helper(self,rate):
        return random.random() < rate

    def record_win(self):
        if self.featured_copy == 0:
            self.featured_copy = 1
            self.first_copy_milestone = self.pull_number
        else:
            self.featured_copy += 1
        self.pity = 0

    def record_extra_win(self):
        self.featured_copy += 1

    def record_history(self,win=True):
        self.history.append((self.pull_number,win))

    def record_extra_history(self,extra_pull_number,win=True):
        self.extra_history.append((self.pull_number,extra_pull_number,win))
            
    def pull(self):
        bonus_rate = 0 if self.pity<self.params["soft_pity_start"] else (self.pity-self.params["soft_pity_start"])*self.params["soft_pity_step"]
        rate = self.params["base_rate"] + bonus_rate
        self.pull_number += 1
        self.pity += 1
        if self.pity == self.params["hard_pity"]: # hard pity reached
            self.record_win()
            self.record_history()
        else:
            if self.pull_helper(rate): #normal pull
                if self.pull_helper(self.params["featured_prob"]):
                    self.record_win()
                    self.record_history()
                else:
                    if self.failsafe5050:
                        if self.pull_helper(1/(1+self.params["number_of_other_high_quality_char"])):
                            self.record_win()
                            self.record_history()
                        else:
                            self.record_history(False)
                    else:
                        self.record_history(False)
        if self.params["bonus_pull"] is not None:
            if self.pity in self.params["bonus_pull"]["milestone"]:
                index = self.params["bonus_pull"]["milestone"].index(self.pity)
                reward = self.params["bonus_pull"]["extra"][index]
                if reward == 10: # 10 pulls
                    for i in range(10):
                        if self.pull_helper(self.params["base_rate"]):
                            if self.pull_helper(self.params["featured_prob"]):
                                self.record_extra_win()
                                self.record_extra_history(i)
                            else:
                                if self.failsafe5050:
                                    if self.pull_helper(1/(1+self.params["number_of_other_high_quality_char"])):
                                        self.record_extra_win()
                                        self.record_extra_history(i)
                                    else:
                                        self.record_extra_history(i,False)
                                else:
                                    self.record_extra_history(i,False)
                elif reward == "char":
                    self.featured_copy += 1

        



