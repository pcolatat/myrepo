# Step 3 (R): psychometrics, group comparisons, regression, and charts.
#
# Inputs : data/survey_clean.csv, data/items.csv
# Outputs: output/*.csv (tables) and output/*.png (charts)
# Depends: base R + ggplot2

suppressPackageStartupMessages(library(ggplot2))

dir.create("output", showWarnings = FALSE)

svy   <- read.csv("data/survey_clean.csv", stringsAsFactors = FALSE)
items <- read.csv("data/items.csv", stringsAsFactors = FALSE)
q     <- items$item
svy$Department <- relevel(factor(svy$Department), ref = "Operations")

# Brand palette
NAVY <- "#003057"; YELLOW <- "#FAD141"; GRAY <- "#6B7280"; LIGHT <- "#EAECF0"

# ---- 1. Reliability: Cronbach's alpha (complete cases) -----------------------
cronbach <- function(m) {
  k <- ncol(m)
  (k / (k - 1)) * (1 - sum(apply(m, 2, var)) / var(rowSums(m)))
}
m <- as.matrix(na.omit(svy[, q]))
alpha <- cronbach(m)
alpha_drop <- sapply(q, function(i) cronbach(m[, setdiff(q, i), drop = FALSE]))
write.csv(data.frame(alpha = alpha, n_complete = nrow(m), k = length(q)),
          "output/alpha.csv", row.names = FALSE)
write.csv(data.frame(item = q, alpha_if_deleted = alpha_drop,
                     item_rest_r = sapply(q, function(i)
                       cor(m[, i], rowSums(m[, setdiff(q, i)])))),
          "output/alpha_if_deleted.csv", row.names = FALSE)

# ---- 2. Engagement score and department means -------------------------------
# Score = mean of answered items; require at least 8 of 10 answered.
answered <- rowSums(!is.na(svy[, q]))
svy$engagement <- ifelse(answered >= 8, rowMeans(svy[, q], na.rm = TRUE), NA)
scored <- svy[!is.na(svy$engagement), ]

dept <- do.call(rbind, lapply(split(scored, scored$Department), function(d) {
  n <- nrow(d); mu <- mean(d$engagement); se <- sd(d$engagement) / sqrt(n)
  data.frame(department = d$Department[1], n = n, mean = mu, sd = sd(d$engagement),
             ci_low = mu - qt(0.975, n - 1) * se, ci_high = mu + qt(0.975, n - 1) * se)
}))
dept <- dept[order(-dept$mean), ]
write.csv(dept, "output/dept_means.csv", row.names = FALSE)

# ---- 3. Regression: engagement ~ tenure + department ------------------------
fit <- lm(engagement ~ Tenure + Department, data = scored)
ci  <- confint(fit)
co  <- summary(fit)$coefficients
write.csv(data.frame(term = rownames(co), estimate = co[, 1], std_error = co[, 2],
                     t = co[, 3], p = co[, 4], ci_low = ci[, 1], ci_high = ci[, 2]),
          "output/regression.csv", row.names = FALSE)
s <- summary(fit)
write.csv(data.frame(n = nobs(fit), r_squared = s$r.squared,
                     adj_r_squared = s$adj.r.squared,
                     f = s$fstatistic[1],
                     f_p = pf(s$fstatistic[1], s$fstatistic[2], s$fstatistic[3],
                              lower.tail = FALSE)),
          "output/model_fit.csv", row.names = FALSE)

# ---- 4. Chart: diverging stacked Likert bars ---------------------------------
lik <- do.call(rbind, lapply(q, function(i) {
  x <- svy[[i]][!is.na(svy[[i]])]
  p <- as.numeric(table(factor(x, levels = 1:5))) / length(x)
  start <- -(p[1] + p[2] + p[3] / 2)          # neutral straddles zero
  edges <- start + c(0, cumsum(p))
  data.frame(item = i, response = factor(1:5), xmin = edges[1:5], xmax = edges[2:6],
             agree = p[4] + p[5])
}))
ord <- unique(lik[order(lik$agree), "item"])
lik$y <- match(lik$item, ord)
lik$label <- paste0(lik$item, ifelse(items$reverse_coded[match(lik$item, q)] %in%
                                       c("True", "TRUE", TRUE), " (R)", ""))
resp_labels <- c("Strongly disagree", "Disagree", "Neutral", "Agree", "Strongly agree")
resp_cols   <- c("#92400E", "#D4A373", "#C9CDD4", "#5B7FA6", NAVY)

p1 <- ggplot(lik) +
  geom_rect(aes(xmin = xmin, xmax = xmax, ymin = y - 0.38, ymax = y + 0.38,
                fill = response), colour = "white", linewidth = 0.3) +
  geom_vline(xintercept = 0, colour = "#1A1A1A", linewidth = 0.4) +
  scale_y_continuous(breaks = seq_along(ord),
                     labels = unique(lik$label[order(lik$y)])) +
  scale_x_continuous(labels = function(x) paste0(abs(round(x * 100)), "%"),
                     limits = c(-1, 1)) +
  scale_fill_manual(values = resp_cols, labels = resp_labels, name = NULL) +
  labs(x = NULL, y = NULL,
       title = "Item responses (sorted by % agree)",
       subtitle = "(R) = reverse-coded; shown after recoding, so right = favorable") +
  theme_minimal(base_size = 11) +
  theme(legend.position = "bottom", panel.grid.major.y = element_blank(),
        panel.grid.minor = element_blank(),
        plot.title = element_text(face = "bold", colour = NAVY))
ggsave("output/likert.png", p1, width = 8, height = 4.8, dpi = 150, bg = "white")

# ---- 5. Chart: department means with 95% CI ---------------------------------
dept$department <- factor(dept$department, levels = rev(dept$department))
overall <- mean(scored$engagement)
p2 <- ggplot(dept, aes(x = mean, y = department)) +
  geom_vline(xintercept = overall, linetype = "dashed", colour = GRAY) +
  geom_errorbarh(aes(xmin = ci_low, xmax = ci_high), height = 0.2,
                 colour = NAVY, linewidth = 0.6) +
  geom_point(size = 3.2, colour = NAVY, fill = YELLOW, shape = 21, stroke = 1) +
  annotate("text", x = overall, y = nrow(dept) + 0.45, label = "overall mean",
           colour = GRAY, size = 3, hjust = -0.05) +
  coord_cartesian(clip = "off") +
  labs(x = "Engagement score (1-5)", y = NULL,
       title = "Engagement by department (mean, 95% CI)") +
  theme_minimal(base_size = 11) +
  theme(panel.grid.minor = element_blank(), panel.grid.major.y = element_blank(),
        plot.title = element_text(face = "bold", colour = NAVY),
        panel.background = element_rect(fill = "white", colour = NA))
ggsave("output/dept_means.png", p2, width = 7, height = 3.6, dpi = 150, bg = "white")

cat(sprintf("[analyze] alpha = %.3f (n = %d); R^2 = %.3f; outputs -> output/\n",
            alpha, nrow(m), s$r.squared))
