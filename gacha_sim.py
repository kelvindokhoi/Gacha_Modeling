#PARAMATERS
NUM_TRIALS = 10,000
SEED = 6767 + sum([ord(x) for x in "HUSS! HUSS! HUSS!"])
HSR_params = {
    "base_rate" : 0.6/100,
    "soft_pity_start" : 74,
    "soft_pity_step" : 6/100,
    "hard_pity" : 90,
    "featured_prob" : 50/100,
    "pull_budget" : {
        "F2P" : 90,
        "Monthly Pass" : 110
        } #random number, change later with monthly data
}
AE_params = {
    "base_rate" : 0.6/100,
    "soft_pity_start" : 74,
    "soft_pity_step" : 6/100,
    "hard_pity" : 90,
    "featured_prob" : 50/100,
    "pull_budget" : {
        "F2P" : 90,
        "Monthly Pass" : 110
        } #random number, change later with monthly data
}