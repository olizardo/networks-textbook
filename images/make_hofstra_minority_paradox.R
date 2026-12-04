# Generates images/hofstra-minority-paradox.png for slides/ego-homogeneity.qmd
# ("The Hofstra Minority Paradox" slide) and 28-sna-ego-homo.qmd (@fig-hofstra-paradox).
#
# Measured-midpoint schematic. Every curve is anchored to a coefficient or mean
# reported in Hofstra, Corten, Van Tubergen & Ellison (2017), ASR 82(3):625-656:
#
#   Co-ethnic friends online -- Table 6, "Number of Facebook friends" (per friend):
#     All respondents   -0.002 (SE .001)  p < .05
#     Dutch majority    -0.001 (SE .001)  n.s.     (H3a's "only among minorities")
#     Non-Dutch min.    -0.007 (SE .003)  p < .001
#     Intercept, all respondents 67.935;  Dutch 68.491;  minorities 32.998
#   Same-gender friends online -- Table 7, "Number of Facebook friends":
#     -0.016 (SE .002) p < .001  (pooled; the paper reports no group split)
#     Intercept 58.901. Number of friends in the sample: mean 336.9, SD 177.7
#     (Table 2), so two SD = 355.4 friends.
#   Reported size statement (Results, H3b): a two-SD increase in friends lowers
#     same-gender friends online by 5.7 percent, i.e. -0.016 * 355.4 = 5.69.
#
# The slope of a figure with no axis scale is a slope in PERCENT PER FRIEND.
# Anchoring each line at its model intercept and letting it run the full
# 0-1000 friend range therefore reproduces the published estimates exactly:
# majority falls 68.5 -> 67.5 (flat), minorities 33.0 -> 26.0 (steep).
# The earlier version of this figure drew the majority at ~91% and the
# minorities falling 75 -> 30; both were not supported by the paper's models
# (91.7% is the observed mean of co-ethnic(fb) for Dutch majority, not a size
# trajectory, and Table 4 gives minority group means of 28.5-40.6).
#
# Gender: the paper reports no size coefficient per friend, only the two-SD
# statement (5.7 percentage points for the pooled sample). The green curve is
# therefore anchored at the reported same-gender mean (56.3%) with its slope
# set so that the change across the SD band (307.5 friends) is 5.7 points.
# The baseline it tends toward is 50% by construction (when parents' gender
# stops mattering, same-gender friends equal the population share).
#
# Run from the repo root: Rscript images/make_hofstra_minority_paradox.R
library(ggplot2)

# --- Published estimates (Hofstra et al. 2017) -------------------------------
friends <- seq(0, 1000, by = 1)

coeth_all  <- 67.935
coeth_dut  <- 68.491
coeth_min  <- 32.998
b_all      <- -0.002
b_dut      <- -0.001
b_min      <- -0.007

same_gender_int  <- 58.901
b_gender         <- -0.016

# --- Long-format series -------------------------------------------------------
series <- rbind(
  data.frame(friends, pct = coeth_dut + b_dut * friends,
             grp = "Ethnic majority (Dutch)"),
  data.frame(friends, pct = coeth_min + b_min * friends,
             grp = "Ethnic minorities (Turkish, Moroccan)"),
  data.frame(friends, pct = same_gender_int + b_gender * friends,
             grp = "Gender homogeneity (all)")
)

# End-of-range labels carry the measured slope, since a slope needs its scale.
# The minorities' -0.007 sits next to the majority's -0.001 but both look flat
# on a 0-100 axis, so the ratio is stated in the label and again in a note.
labs <- rbind(
  data.frame(friends = 1010, pct = coeth_dut + b_dut * 1000,
             grp = "Ethnic majority (Dutch)",
             txt = "flat: -0.1 pp per 100 friends (n.s.)"),
  data.frame(friends = 1010, pct = coeth_min + b_min * 1000,
             grp = "Ethnic minorities (Turkish, Moroccan)",
             txt = "steep: -0.7 pp per 100 friends (p < .001)"),
  data.frame(friends = 1010, pct = same_gender_int + b_gender * 1000,
             grp = "Gender homogeneity (all)",
             txt = "-1.6 pp per 100 friends (p < .001)")
)

lab_cols <- c("Ethnic majority (Dutch)" = "#4A6FA5",
              "Ethnic minorities (Turkish, Moroccan)" = "#F0A03C",
              "Gender homogeneity (all)" = "#4CA64C")

ggplot(series, aes(x = friends, y = pct, color = grp)) +
  geom_hline(yintercept = 50, linetype = "dotted", color = "grey55", linewidth = 0.6) +
  annotate("text", x = 12, y = 46.5, label = "50% population baseline",
           hjust = 0, size = 3.9, color = "grey40", fontface = "italic") +
  geom_line(linewidth = 1.5) +
  geom_point(data = series[series$friends == 0, ], size = 3.2) +
  geom_text(data = labs, aes(label = txt), hjust = 0, size = 3.7,
            fontface = "italic", show.legend = FALSE) +
  # Slope marker: the 0-100 axis flattens the minority curve, so draw its
  # rise over the first 250 friends explicitly next to the line.
  annotate("segment", x = 140, xend = 140,
           y = coeth_min + b_min * 140 + 3.6, yend = coeth_min + b_min * 140 - 3.6,
           arrow = arrow(ends = "both", length = unit(2.2, "mm")),
           color = "#F0A03C", linewidth = 0.8) +
  annotate("text", x = 158, y = coeth_min + b_min * 140 + 5.6, hjust = 0,
           size = 3.5, color = "#C97A16", fontface = "italic",
           label = "1.8 pp over 250 friends") +
  scale_color_manual(values = lab_cols, name = "Network dimension") +
  scale_x_continuous(limits = c(0, 1620), breaks = seq(0, 1000, 250),
                     expand = expansion(mult = c(0, 0))) +
  scale_y_continuous(limits = c(0, 100), breaks = seq(0, 100, 25),
                     labels = function(x) paste0(x, "%")) +
  labs(x = "Network size (number of Facebook friends)",
       y = "Percentage of similar friends") +
  theme_minimal(base_size = 15) +
  theme(
    plot.background  = element_rect(fill = "white", color = NA),
    panel.grid.minor = element_blank(),
    panel.grid.major = element_line(color = "grey90", linewidth = 0.4),
    axis.title       = element_text(face = "bold", color = "grey20"),
    axis.text        = element_text(color = "grey35"),
    legend.position  = "bottom",
    legend.title     = element_text(face = "bold"),
    legend.text      = element_text(size = 10.5),
    legend.key.width = unit(1.8, "lines"),
    plot.margin      = margin(10, 14, 8, 10)
  )

ggsave("images/hofstra-minority-paradox.png", width = 10, height = 5.5,
       dpi = 150, bg = "white")
print("Saved images/hofstra-minority-paradox.png")