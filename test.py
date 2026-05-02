import hydra
from hydra.utils import instantiate
from omegaconf import DictConfig


from nemo_curator.pipeline import Pipeline
from nemo_curator.backends.experimental.ray_data.executor import RayDataExecutor


@hydra.main(version_base=None, config_path="configs", config_name="pipeline")
def main(cfg: DictConfig) -> None:
    pipeline = Pipeline(name=cfg.pipeline.name)

    for stage_cfg in cfg.stages:
        stage = instantiate(stage_cfg)
        pipeline.add_stage(stage)

    pipeline.run()



if __name__ == "__main__":
    main()

